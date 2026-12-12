from app.exceptions.base import AppError, NotFoundError


class DatasetMappingNotFoundError(NotFoundError):
    def __init__(self):
        super().__init__("Mapping not found")


class DatasetNotFoundError(NotFoundError):
    def __init__(self):
        super().__init__("Dataset nie został znaleziony")


class DatasetInUseError(AppError):
    status_code = 409

    def __init__(self):
        super().__init__("Nie można usunąć datasetu, który jest używany przez zadanie oczekujące w kolejce lub w trakcie wykonywania.")


class DatasetMergeError(AppError):
    def __init__(self, reason: str):
        super().__init__(f"Błąd podczas scalania pliku: {reason}")


class UnsupportedDatasetFileError(AppError):
    status_code = 400

    def __init__(self):
        super().__init__("Nieobsługiwany format pliku. Dataset musi być archiwum .zip.")

