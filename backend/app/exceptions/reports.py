from app.exceptions.base import NotFoundError, ValidationError


class TaskResultNotFoundError(NotFoundError):
    def __init__(self):
        super().__init__("Wynik ataku nie został jeszcze zapisany")


class AttackNotCompletedError(ValidationError):
    def __init__(self):
        super().__init__("Atak nie został jeszcze ukończony")


class ReportNotFoundError(NotFoundError):
    def __init__(self):
        super().__init__("Raport nie istnieje")
