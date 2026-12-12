export interface UploadedChunk {
  chunkIndex: number;
  totalChunks: number;
  id: string;
  fileName: string;
  size: number;
  name?: string;
  data: Blob;
}

type Row = Record<string, unknown>;

function emptyState() {
  return {
    datasets: [] as Row[],
    customModels: [] as Row[],
    tasks: [] as Row[],
    createdTasks: [] as Row[],
    createdDatasets: [] as Row[],
    datasetChunks: [] as UploadedChunk[],
    modelChunks: [] as UploadedChunk[],
    generatedReports: [] as string[],
  };
}

export const db = emptyState();

export function resetDb() {
  Object.assign(db, emptyState());
}

export function seed(state: Partial<Pick<typeof db, "datasets" | "customModels" | "tasks">>) {
  if (state.datasets) db.datasets = structuredClone(state.datasets);
  if (state.customModels) db.customModels = structuredClone(state.customModels);
  if (state.tasks) db.tasks = structuredClone(state.tasks);
}
