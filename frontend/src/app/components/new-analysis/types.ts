export interface ModelOption {
  id: string;
  name: string;
  description: string;
  layerCount?: number | null;
}

export type TrainingMode = "none" | "finetune" | "full";

export type AttackKnowledgeType = "gradient" | "black_box";

export interface AttackParamSpec {
  key: string;
  label: string;
  type: "int" | "float";
  default: number;
  min: number;
  max: number;
  step: number;
  description: string;
}

export type AttackParams = Record<string, number>;

export interface AttackOption {
  id: string;
  name: string;
  description: string;
  type: AttackKnowledgeType;
  params?: AttackParamSpec[];
}

export interface AttackProps {
  selectedAttack: string;
  attacks: AttackOption[];
  onAttackChange: (value: string) => void;
  attackParams?: AttackParams;
  onAttackParamsChange?: (params: AttackParams) => void;
}

export interface StepMetadata {
  title: string;
  description: string;
  progressLabel: string;
}

export interface CustomModel {
  modelId: string;
  name: string;
  fileName: string;
  layerCount?: number | null;
}

export interface DatasetProps {
  folderPath: string;
  selectedFilesCount: number;
  onFolderPathChange: (path: string) => void;
  onFilesCountChange: (count: number) => void;
  onFilesSelected: (files: File[]) => void;
  onSubfoldersChange?: (folders: string[]) => void;
}