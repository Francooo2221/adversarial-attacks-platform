from app.exceptions.base import NotFoundError, ValidationError


class TaskNotFoundError(NotFoundError):
    def __init__(self):
        super().__init__("Nie znaleziono zadania")


class UnknownModelError(ValidationError):
    def __init__(self, model: str):
        super().__init__(f"Nieznany model: {model}")


class UnknownDatasetError(ValidationError):
    def __init__(self, dataset_id: str):
        super().__init__(f"Nieznany dataset: {dataset_id}")


class UnknownAttackError(ValidationError):
    def __init__(self, attack: str):
        super().__init__(f"Nieznany atak: {attack}")


class AttackNotAllowedError(ValidationError):
    def __init__(self):
        super().__init__("Nie można wybrać ataku dla już zaatakowanego datasetu.")


class AttackRequiredError(ValidationError):
    def __init__(self):
        super().__init__("Atak jest wymagany dla nie zaatakowanego datasetu.")


class InvalidLimitError(ValidationError):
    def __init__(self):
        super().__init__("Limit musi być liczbą całkowitą większą od zera.")


class DatasetNotReadyError(ValidationError):
    def __init__(self, status: str, error: str | None = None):
        message = "Dataset jest jeszcze przetwarzany." if status == "processing" else "Przetwarzanie datasetu nie powiodło się."
        if error:
            message += f" ({error})"
        super().__init__(message)


class InvalidTrainingParamsError(ValidationError):
    def __init__(self, message: str):
        super().__init__(message)


class InvalidAttackParamsError(ValidationError):
    def __init__(self, message: str):
        super().__init__(message)


class TaskNotCancellableError(ValidationError):
    def __init__(self):
        super().__init__("Można anulować tylko zadania w kolejce lub w trakcie wykonywania.")
