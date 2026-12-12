import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { deflateSync } from "node:zlib";

export const GENERATED_DIR = path.join(import.meta.dirname, "generated");
export const MODEL_FILE = path.join(GENERATED_DIR, "tiny_model.pt");

export const DATASETS = {
  auto: path.join(GENERATED_DIR, "zwierzeta"),
  manual: path.join(GENERATED_DIR, "podzielone"),
  attacked: path.join(GENERATED_DIR, "zaatakowane"),
};

const CLASS_COLORS: Record<string, [number, number, number]> = {
  cat: [220, 120, 40],
  dog: [40, 90, 200],
};

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(buffer: Buffer) {
  let crc = 0xffffffff;
  for (const byte of buffer) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function pngChunk(type: string, data: Buffer) {
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const typeAndData = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(typeAndData));
  return Buffer.concat([length, typeAndData, crc]);
}

function png(size: number, [r, g, b]: [number, number, number], seed: number) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(size, 0);
  header.writeUInt32BE(size, 4);
  header.set([8, 2, 0, 0, 0], 8);
  const rows: number[] = [];
  for (let y = 0; y < size; y++) {
    rows.push(0);
    for (let x = 0; x < size; x++) {
      const noise = ((x * 31 + y * 17 + seed * 13) % 40) - 20;
      rows.push(clamp(r + noise), clamp(g + noise), clamp(b + noise));
    }
  }
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    pngChunk("IHDR", header),
    pngChunk("IDAT", deflateSync(Buffer.from(rows))),
    pngChunk("IEND", Buffer.alloc(0)),
  ]);
}

function clamp(value: number) {
  return Math.max(0, Math.min(255, value));
}

function writeClasses(dir: string, imagesPerClass: number) {
  for (const [className, color] of Object.entries(CLASS_COLORS)) {
    const classDir = path.join(dir, className);
    mkdirSync(classDir, { recursive: true });
    for (let i = 0; i < imagesPerClass; i++) {
      writeFileSync(path.join(classDir, `img${i}.png`), png(32, color, i));
    }
  }
}

export function generateDatasets() {
  rmSync(DATASETS.auto, { recursive: true, force: true });
  rmSync(DATASETS.manual, { recursive: true, force: true });
  rmSync(DATASETS.attacked, { recursive: true, force: true });

  writeClasses(DATASETS.auto, 10);
  for (const split of ["train", "val", "test"]) writeClasses(path.join(DATASETS.manual, split), 3);
  for (const split of ["train", "val", "test", "attacked_test"]) writeClasses(path.join(DATASETS.attacked, split), 3);
}
