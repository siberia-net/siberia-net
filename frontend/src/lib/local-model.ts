import { Box3, Group, LoadingManager, Mesh, SkinnedMesh, Texture, Vector3 } from "three";
import type { Material } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

export type LocalModel = { name: string; object: Group; dispose: () => void };
const MAX_BYTES = 25 * 1024 * 1024;

class ModelFileError extends Error {
  override name = "ModelFileError";
}

function release(object: Group) {
  const materials = new Set<Material>();
  object.traverse((node) => {
    if (!(node instanceof Mesh)) return;
    if (node instanceof SkinnedMesh) node.skeleton.dispose();
    node.geometry.dispose();
    for (const material of Array.isArray(node.material) ? node.material : [node.material]) {
      materials.add(material);
    }
  });
  const textures = new Set<Texture>();
  for (const material of materials) {
    for (const value of Object.values(material)) {
      if (value instanceof Texture) textures.add(value);
    }
    material.dispose();
  }
  for (const texture of textures) {
    if (typeof ImageBitmap !== "undefined" && texture.image instanceof ImageBitmap) texture.image.close();
    texture.dispose();
  }
}

export async function loadLocalModel(file: File): Promise<LocalModel> {
  if (!file.name.toLowerCase().endsWith(".glb")) throw new ModelFileError("Выберите файл .glb.");
  if (file.size > MAX_BYTES) throw new ModelFileError("Файл больше 25 МБ.");
  const data = await file.arrayBuffer();
  const header = new DataView(data);
  if (data.byteLength < 20 || header.getUint32(0, true) !== 0x46546c67 ||
    header.getUint32(4, true) !== 2 || header.getUint32(8, true) !== data.byteLength ||
    header.getUint32(16, true) !== 0x4e4f534a || header.getUint32(12, true) > data.byteLength - 20) {
    throw new ModelFileError("Файл повреждён или имеет неподдерживаемый формат. Нужен GLB 2.0.");
  }

  const manager = new LoadingManager().setURLModifier((url) => {
    if (url.startsWith("blob:") || url.startsWith("data:")) return url;
    throw new ModelFileError("Для локального просмотра экспортируйте GLB со встроенными ресурсами.");
  });
  // Require a self-contained container. The loader can still create blob URLs from binary textures.
  const manifest: { buffers?: { uri?: string }[]; images?: { uri?: string }[] } = JSON.parse(
    new TextDecoder().decode(new Uint8Array(data, 20, header.getUint32(12, true))),
  );
  if (manifest.buffers?.some((item) => item.uri) || manifest.images?.some((item) => item.uri)) {
    throw new ModelFileError("Для локального просмотра экспортируйте GLB со встроенными ресурсами.");
  }

  const { scene, scenes } = await new GLTFLoader(manager).parseAsync(data, "");
  const bounds = new Box3().setFromObject(scene);
  const size = bounds.getSize(new Vector3());
  const extent = Math.max(size.x, size.y, size.z);
  const dispose = () => scenes.forEach(release);
  if (bounds.isEmpty() || !Number.isFinite(extent) || extent <= 0) {
    dispose();
    throw new ModelFileError("В файле нет геометрии, которую можно показать.");
  }
  const center = bounds.getCenter(new Vector3());
  const object = new Group();
  const scale = 2.45 / extent;
  const normalized = new Group();
  normalized.scale.setScalar(scale);
  normalized.position.copy(center).multiplyScalar(-scale);
  normalized.add(scene);
  object.add(normalized);
  return { name: file.name, object, dispose };
}
