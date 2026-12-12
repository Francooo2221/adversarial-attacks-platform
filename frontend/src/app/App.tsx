import { useEffect } from "react";
import { RouterProvider } from "react-router";
import { router } from "./routes";
import { Toaster } from "./components/ui/sonner";
import { loadModelsAndAttacks } from "./components/new-analysis/constants";

export default function App() {
  useEffect(() => {
    loadModelsAndAttacks();
  }, []);

  return (
    <>
      <RouterProvider router={router} />
      <Toaster />
    </>
  );
}