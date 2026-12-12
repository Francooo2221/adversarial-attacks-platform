import { render, screen, fireEvent, within } from "@testing-library/react";
import { expect, it, vi, describe } from "vitest";
import { SelectModel } from "./model-selection";
import "@testing-library/jest-dom/vitest";

describe("SelectModel", () => {
  const mockModels = [
    { id: "resnet50", name: "ResNet-50", description: "Klasyczny model splotowy", layerCount: 54 },
    { id: "vgg16", name: "VGG-16", description: "Bardzo głęboka sieć" },
    { id: "custom:abc123", name: "Mój model", description: "Model użytkownika (model.pt)" },
  ];

  const defaultProps = {
    models: mockModels,
    onModelChange: () => { },
    trainingMode: "finetune" as const,
    epochs: 3,
    learningRate: 0.0001,
    onTrainingModeChange: () => { },
    onEpochsChange: () => { },
    onLearningRateChange: () => { },
  };

  it("powinien wyświetlić kartę z opisem wybranego modelu", () => {
    render(<SelectModel {...defaultProps} selectedModel="resnet50" />);
    expect(screen.getByText(/Wybrany model:/i)).toBeInTheDocument();
    expect(screen.getAllByText("ResNet-50").length).toBeGreaterThan(0);
  });

  it("nie powinien wyświetlać karty, gdy żaden model nie jest wybrany", () => {
    render(<SelectModel {...defaultProps} selectedModel="" />);
    expect(screen.queryByText(/Wybrany model:/i)).not.toBeInTheDocument();
  });

  it("powinien wyświetlić placeholder, gdy nie ma wybranego modelu", () => {
    render(<SelectModel {...defaultProps} selectedModel="" />);
    expect(screen.getByText(/Wybierz model\.\.\./i)).toBeInTheDocument();
  });

  it("dla modelu bazowego powinien pokazać fine-tuning i pełne uczenie, bez opcji pominięcia treningu", () => {
    render(<SelectModel {...defaultProps} selectedModel="resnet50" />);
    expect(screen.getAllByRole("radio")).toHaveLength(2);
    expect(screen.queryByRole("radio", { name: /już w pełni wyuczony/i })).not.toBeInTheDocument();
  });

  it("dla modelu bazowego powinien opisać fine-tuning jako start z wag ImageNet", () => {
    render(<SelectModel {...defaultProps} selectedModel="resnet50" />);
    expect(screen.getByText(/wag wyuczonych na ImageNet/i)).toBeInTheDocument();
  });

  it("dla modelu customowego powinien pokazać trzy tryby i poinformować, że przesłany plik się nie zmieni", () => {
    render(<SelectModel {...defaultProps} selectedModel="custom:abc123" trainingMode="none" />);
    expect(screen.getAllByRole("radio")).toHaveLength(3);
    expect(screen.getByText(/przesłany plik pozostaje bez zmian/i)).toBeInTheDocument();
  });

  it("nie powinien pokazywać pól epok/learning rate, gdy model jest już wyuczony", () => {
    render(<SelectModel {...defaultProps} selectedModel="custom:abc123" trainingMode="none" />);
    expect(screen.queryByLabelText(/Liczba epok/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Learning rate/i)).not.toBeInTheDocument();
  });

  it("powinien pokazać pola epok/learning rate przy pełnym uczeniu, ale bez mrożenia warstw", () => {
    render(<SelectModel {...defaultProps} selectedModel="custom:abc123" trainingMode="full" />);
    expect(screen.getByLabelText(/Liczba epok/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Learning rate/i)).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /Zamroź początkowe warstwy/i })).not.toBeInTheDocument();
  });

  it("powinien wywołać onTrainingModeChange po wybraniu trybu", () => {
    const onTrainingModeChange = vi.fn();
    render(
      <SelectModel
        {...defaultProps}
        selectedModel="custom:abc123"
        trainingMode="none"
        onTrainingModeChange={onTrainingModeChange}
      />
    );

    fireEvent.click(screen.getByRole("radio", { name: /Pełne uczenie/i }));

    expect(onTrainingModeChange).toHaveBeenCalledWith("full");
  });

  it("powinien wywołać onEpochsChange przy zmianie liczby epok", () => {
    const onEpochsChange = vi.fn();
    render(
      <SelectModel
        {...defaultProps}
        selectedModel="resnet50"
        onEpochsChange={onEpochsChange}
      />
    );

    fireEvent.change(screen.getByLabelText(/Liczba epok/i), { target: { value: "10" } });

    expect(onEpochsChange).toHaveBeenCalledWith(10);
  });

  it("powinien pokazać checkbox mrożenia warstw przy treningu, a pole liczby dopiero po jego zaznaczeniu", () => {
    const onFreezeEnabledChange = vi.fn();
    const { rerender } = render(
      <SelectModel {...defaultProps} selectedModel="resnet50" onFreezeEnabledChange={onFreezeEnabledChange} />
    );

    expect(screen.queryByLabelText(/Liczba zamrożonych warstw/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: /Zamroź początkowe warstwy/i }));
    expect(onFreezeEnabledChange).toHaveBeenCalledWith(true);

    rerender(<SelectModel {...defaultProps} selectedModel="resnet50" freezeEnabled={true} freezeLayers={10} />);
    expect(screen.getByLabelText(/Liczba zamrożonych warstw/i)).toHaveValue(10);
    expect(screen.getByText(/możesz zamrozić od 1 do 53/i)).toBeInTheDocument();
  });

  it("nie powinien pozwolić wpisać więcej warstw, niż model może zamrozić", () => {
    const onFreezeLayersChange = vi.fn();
    render(
      <SelectModel
        {...defaultProps}
        selectedModel="resnet50"
        freezeEnabled={true}
        freezeLayers={10}
        onFreezeLayersChange={onFreezeLayersChange}
      />
    );

    fireEvent.change(screen.getByLabelText(/Liczba zamrożonych warstw/i), { target: { value: "500" } });

    expect(onFreezeLayersChange).toHaveBeenCalledWith(53);
  });

  it("przy niepoprawnej liczbie warstw powinien podać dopuszczalny zakres", () => {
    const { rerender } = render(
      <SelectModel {...defaultProps} selectedModel="resnet50" freezeEnabled={true} freezeLayers={0} />
    );
    expect(screen.getByText("Podaj liczbę całkowitą od 1 do 53.")).toBeInTheDocument();

    rerender(<SelectModel {...defaultProps} selectedModel="custom:abc123" freezeEnabled={true} freezeLayers={0} />);
    expect(screen.getByText("Podaj liczbę całkowitą co najmniej 1.")).toBeInTheDocument();
  });

  it("dla modelu wgranego z pliku powinien poinformować, że liczba warstw zostanie sprawdzona przy treningu", () => {
    render(<SelectModel {...defaultProps} selectedModel="custom:abc123" freezeEnabled={true} />);

    expect(screen.getByText(/Liczba warstw tego modelu nie jest znana/i)).toBeInTheDocument();
  });
});
