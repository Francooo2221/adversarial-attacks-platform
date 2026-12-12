import { createBrowserRouter } from "react-router";
import { Layout } from "./components/layout";
import { NewAnalysis } from "./components/new-analysis/new-analysis";
import { Tasks } from "./components/tasks/tasks";
import { Datasets } from "./components/datasets/datasets";
import { CustomModels } from "./components/custom-models/custom-models";

export const router = createBrowserRouter([
  {
    path: "/",
    Component: Layout,
    children: [
      { index: true, Component: NewAnalysis },
      { path: "tasks", Component: Tasks },
      { path: "datasets", Component: Datasets },
      { path: "custom-models", Component: CustomModels }
    ],
  },
]);
