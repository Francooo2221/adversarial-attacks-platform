from app.exceptions.base import AppError


class ChunkWriteError(AppError):
    def __init__(self, reason: str):
        super().__init__(f"Błąd zapisu fragmentu: {reason}")


class FileSizeLimitExceededError(AppError):
    status_code = 400

    def __init__(self):
        super().__init__("Plik przekracza dopuszczalny rozmiar.")

