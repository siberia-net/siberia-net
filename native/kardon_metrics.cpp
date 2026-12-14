// Fast image preflight for KARDON: perceptual dHash + quality metrics via WIC.
// Uses Windows Imaging Component (WIC), so no third-party image libraries.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wincodec.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

#pragma comment(lib, "windowscodecs.lib")
#pragma comment(lib, "ole32.lib")

struct KardonMetrics {
    int width;
    int height;
    double mean;
    double contrast;
    double sharpness;
    double dark_fraction;
    double bright_fraction;
    char dhash[17];
};

static bool to_wide(const char* path, wchar_t* wide, int cap) {
    if (!path || !path[0]) return false;
    return MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, cap) > 0;
}

static bool open_frame(IWICImagingFactory* factory, const wchar_t* wide,
                       IWICBitmapDecoder** decoder, IWICBitmapFrameDecode** frame) {
    if (FAILED(factory->CreateDecoderFromFilename(wide, nullptr, GENERIC_READ,
                                                  WICDecodeMetadataCacheOnLoad, decoder))) {
        return false;
    }
    if (FAILED((*decoder)->GetFrame(0, frame))) {
        (*decoder)->Release();
        *decoder = nullptr;
        return false;
    }
    return true;
}

// Один CopyPixels на весь уменьшенный кадр: WIC не пересчитывает масштаб на каждый пиксель.
static bool copy_scaled_bgr(IWICImagingFactory* factory, IWICBitmapSource* frame, UINT width, UINT height,
                            WICBitmapInterpolationMode mode, std::vector<BYTE>& buffer) {
    IWICBitmapScaler* scaler = nullptr;
    IWICFormatConverter* converter = nullptr;
    bool ok = false;
    buffer.resize(static_cast<size_t>(width) * height * 3);
    if (SUCCEEDED(factory->CreateBitmapScaler(&scaler)) &&
        SUCCEEDED(scaler->Initialize(frame, width, height, mode)) &&
        SUCCEEDED(factory->CreateFormatConverter(&converter)) &&
        SUCCEEDED(converter->Initialize(scaler, GUID_WICPixelFormat24bppBGR,
                                        WICBitmapDitherTypeNone, nullptr, 0.0,
                                        WICBitmapPaletteTypeCustom))) {
        const UINT stride = width * 3;
        ok = SUCCEEDED(converter->CopyPixels(nullptr, stride, static_cast<UINT>(buffer.size()), buffer.data()));
    }
    if (converter) converter->Release();
    if (scaler) scaler->Release();
    return ok;
}

static bool compute_dhash(IWICImagingFactory* factory, IWICBitmapSource* frame, char* out) {
    std::vector<BYTE> pixels;
    if (!copy_scaled_bgr(factory, frame, 9, 8, WICBitmapInterpolationModeFant, pixels)) return false;
    auto gray = [&](UINT x, UINT y) -> int {
        const BYTE* p = &pixels[(y * 9 + x) * 3];
        return (p[2] * 299 + p[1] * 587 + p[0] * 114) / 1000;
    };
    unsigned long long value = 0;
    for (UINT y = 0; y < 8; ++y) {
        int previous = gray(0, y);
        for (UINT x = 1; x < 9; ++x) {
            int current = gray(x, y);
            value = (value << 1) | (current > previous ? 1ULL : 0ULL);
            previous = current;
        }
    }
    if (value == 0) return false;
    std::snprintf(out, 17, "%016llx", value);
    return true;
}

extern "C" __declspec(dllexport) int kardon_dhash(const char* path, char* out, int cap) {
    if (!path || !out || cap < 17) return 0;
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IWICImagingFactory* factory = nullptr;
    IWICBitmapDecoder* decoder = nullptr;
    IWICBitmapFrameDecode* frame = nullptr;
    wchar_t wide[MAX_PATH * 2] = {0};
    int ok = 0;
    if (to_wide(path, wide, MAX_PATH * 2) &&
        SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&factory))) &&
        open_frame(factory, wide, &decoder, &frame)) {
        char hash[17] = {0};
        if (compute_dhash(factory, frame, hash)) {
            std::snprintf(out, cap, "%s", hash);
            ok = 1;
        }
    }
    if (frame) frame->Release();
    if (decoder) decoder->Release();
    if (factory) factory->Release();
    CoUninitialize();
    return ok;
}

extern "C" __declspec(dllexport) int kardon_analyze(const char* path, KardonMetrics* out) {
    if (!path || !out) return 0;
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IWICImagingFactory* factory = nullptr;
    IWICBitmapDecoder* decoder = nullptr;
    IWICBitmapFrameDecode* frame = nullptr;
    wchar_t wide[MAX_PATH * 2] = {0};
    int ok = 0;
    if (to_wide(path, wide, MAX_PATH * 2) &&
        SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&factory))) &&
        open_frame(factory, wide, &decoder, &frame)) {
        UINT width = 0, height = 0;
        char hash[17] = {0};
        if (SUCCEEDED(frame->GetSize(&width, &height)) && width > 0 && height > 0 &&
            compute_dhash(factory, frame, hash)) {
            UINT sw = width, sh = height;
            const UINT limit = 512;
            if (width >= height && width > limit) {
                sw = limit;
                sh = std::max<UINT>(1, static_cast<UINT>(std::lround(static_cast<double>(height) * limit / width)));
            } else if (height > width && height > limit) {
                sh = limit;
                sw = std::max<UINT>(1, static_cast<UINT>(std::lround(static_cast<double>(width) * limit / height)));
            }
            std::vector<BYTE> pixels;
            if (copy_scaled_bgr(factory, frame, sw, sh, WICBitmapInterpolationModeHighQualityCubic, pixels)) {
                const size_t count = static_cast<size_t>(sw) * sh;
                std::vector<double> gray(count);
                double sum = 0.0, sum_sq = 0.0;
                size_t dark = 0, bright = 0;
                for (size_t i = 0; i < count; ++i) {
                    const BYTE* p = &pixels[i * 3];
                    const double value = (p[2] * 299 + p[1] * 587 + p[0] * 114) / 1000.0;
                    gray[i] = value;
                    sum += value;
                    sum_sq += value * value;
                    if (value < 18.0) ++dark;
                    if (value > 242.0) ++bright;
                }
                const double mean = sum / static_cast<double>(count);
                const double variance = std::max(0.0, sum_sq / static_cast<double>(count) - mean * mean);
                // Края как в PIL ImageFilter.FIND_EDGES: ядро 3x3, отклик ограничен 0..255,
                // граничные пиксели сохраняют исходную яркость (так их считает Pillow).
                double edge_sum = 0.0, edge_sq = 0.0;
                const double edge_count = static_cast<double>(count);
                for (UINT y = 0; y < sh; ++y) {
                    for (UINT x = 0; x < sw; ++x) {
                        const size_t idx = static_cast<size_t>(y) * sw + x;
                        double response;
                        if (x == 0 || y == 0 || x + 1 >= sw || y + 1 >= sh) {
                            response = gray[idx];
                        } else {
                            response = 8.0 * gray[idx]
                                - gray[idx - sw - 1] - gray[idx - sw] - gray[idx - sw + 1]
                                - gray[idx - 1] - gray[idx + 1]
                                - gray[idx + sw - 1] - gray[idx + sw] - gray[idx + sw + 1];
                            if (response < 0.0) response = 0.0;
                            else if (response > 255.0) response = 255.0;
                        }
                        edge_sum += response;
                        edge_sq += response * response;
                    }
                }
                const double edge_mean = edge_sum / edge_count;
                const double sharpness = std::max(0.0, edge_sq / edge_count - edge_mean * edge_mean);
                out->width = static_cast<int>(width);
                out->height = static_cast<int>(height);
                out->mean = mean;
                out->contrast = std::sqrt(variance);
                out->sharpness = sharpness;
                out->dark_fraction = static_cast<double>(dark) / static_cast<double>(count);
                out->bright_fraction = static_cast<double>(bright) / static_cast<double>(count);
                std::snprintf(out->dhash, 17, "%s", hash);
                ok = 1;
            }
        }
    }
    if (frame) frame->Release();
    if (decoder) decoder->Release();
    if (factory) factory->Release();
    CoUninitialize();
    return ok;
}
