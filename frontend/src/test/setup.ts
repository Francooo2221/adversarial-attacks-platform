import "@testing-library/jest-dom/vitest";
import { Blob as NodeBlob, File as NodeFile } from "node:buffer";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";
import { resetDb } from "./msw/db";
import { server } from "./msw/server";

const nativeFormData = (
  await new Response("", { headers: { "Content-Type": "application/x-www-form-urlencoded" } }).formData()
).constructor as typeof FormData;
Object.assign(globalThis, { Blob: NodeBlob, File: NodeFile, FormData: nativeFormData });

class BlobFileReader {
  result: string | ArrayBuffer | null = null;
  error: Error | null = null;
  readyState = 0;
  onload: ((event: ProgressEvent) => void) | null = null;
  onerror: ((event: ProgressEvent) => void) | null = null;
  onloadend: ((event: ProgressEvent) => void) | null = null;

  readAsArrayBuffer(blob: Blob) {
    this.read(blob.arrayBuffer().then((buffer) => {
      const copy = new ArrayBuffer(buffer.byteLength);
      new Uint8Array(copy).set(new Uint8Array(buffer));
      return copy;
    }));
  }

  readAsText(blob: Blob) {
    this.read(blob.text());
  }

  private read(pending: Promise<string | ArrayBuffer>) {
    this.readyState = 1;
    pending.then(
      (result) => this.finish("load", result, null),
      (error: Error) => this.finish("error", null, error),
    );
  }

  private finish(type: "load" | "error", result: string | ArrayBuffer | null, error: Error | null) {
    this.readyState = 2;
    this.result = result;
    this.error = error;
    for (const name of [type, "loadend"] as const) {
      const event = { type: name, target: this } as unknown as ProgressEvent;
      (name === "load" ? this.onload : name === "error" ? this.onerror : this.onloadend)?.call(this, event);
    }
  }
}
globalThis.FileReader = BlobFileReader as unknown as typeof FileReader;

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver;
Element.prototype.hasPointerCapture ??= () => false;
Element.prototype.setPointerCapture ??= () => {};
Element.prototype.releasePointerCapture ??= () => {};
Element.prototype.scrollIntoView ??= () => {};

URL.createObjectURL ??= () => "blob:mock";
URL.revokeObjectURL ??= () => {};

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  cleanup();
  server.resetHandlers();
  resetDb();
});
afterAll(() => server.close());
