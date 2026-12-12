from app.exceptions.base import AppError, ValidationError


class UnsupportedModelFileError(ValidationError):
    def __init__(self):
        super().__init__("Dozwolone są tylko pliki .pt lub .pth")


class ModelMergeError(AppError):
    def __init__(self, reason: str):
        super().__init__(f"Błąd podczas scalania pliku modelu: {reason}")


class ModelInUseError(AppError):
    status_code = 409

    def __init__(self):
        super().__init__("Nie można usunąć modelu, który jest używany przez zadanie oczekujące w kolejce lub w trakcie wykonywania.")
