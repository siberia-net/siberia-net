// Fast perceptual hash for KARDON import preflight.
// Uses Windows Imaging Component (WIC), so no third-party image libraries.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wincodec.h>
#include <cstdio>
#include <cstring>

#pragma comment(lib, "windowscodecs.lib")
#pragma comment(lib, "ole32.lib")

static bool gray_at(IWICBitmapSource* source, UINT x, UINT y, BYTE* out) {
    BYTE pixel[3] = {0, 0, 0};
    WICRect rect = {static_cast<INT>(x), static_cast<INT>(y), 1, 1};
    if (FAILED(source->CopyPixels(&rect, 3, 3, pixel))) return false;
    *out = static_cast<BYTE>((pixel[2] * 299 + pixel[1] * 587 + pixel[0] * 114) / 1000);
    return true;
}

extern "C" __declspec(dllexport) int kardon_dhash(const char* path, char* out, int cap) {
    if (!path || !out || cap < 17) return 0;
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IWICImagingFactory* factory = nullptr;
    IWICBitmapDecoder* decoder = nullptr;
    IWICBitmapFrameDecode* frame = nullptr;
    IWICBitmapScaler* scaler = nullptr;
    IWICFormatConverter* converter = nullptr;
    int ok = 0;
    wchar_t wide[MAX_PATH * 2] = {0};
    MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, MAX_PATH * 2);

    if (SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_PPV_ARGS(&factory))) &&
        SUCCEEDED(factory->CreateDecoderFromFilename(wide, nullptr, GENERIC_READ,
                                                      WICDecodeMetadataCacheOnDemand, &decoder)) &&
        SUCCEEDED(decoder->GetFrame(0, &frame)) &&
        SUCCEEDED(factory->CreateBitmapScaler(&scaler)) &&
        SUCCEEDED(scaler->Initialize(frame, 9, 8, WICBitmapInterpolationModeFant)) &&
        SUCCEEDED(factory->CreateFormatConverter(&converter)) &&
        SUCCEEDED(converter->Initialize(scaler, GUID_WICPixelFormat24bppBGR,
                                        WICBitmapDitherTypeNone, nullptr, 0.0,
                                        WICBitmapPaletteTypeCustom))) {
        unsigned long long value = 0;
        for (UINT y = 0; y < 8; ++y) {
            BYTE previous = 0;
            gray_at(converter, 0, y, &previous);
            for (UINT x = 1; x < 9; ++x) {
                BYTE current = 0;
                if (!gray_at(converter, x, y, &current)) {
                    value = 0;
                    break;
                }
                value = (value << 1) | (current > previous ? 1ULL : 0ULL);
                previous = current;
            }
        }
        if (value != 0) {
            std::snprintf(out, cap, "%016llx", value);
            ok = 1;
        }
    }
    if (converter) converter->Release();
    if (scaler) scaler->Release();
    if (frame) frame->Release();
    if (decoder) decoder->Release();
    if (factory) factory->Release();
    CoUninitialize();
    return ok;
}
