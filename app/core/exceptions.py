class AppError(Exception):
    """Base class untuk semua error bisnis aplikasi."""
    status_code = 400

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class MemberNotActiveError(AppError):
    pass


class SavingsRecordNotFoundError(AppError):
    pass


class InsufficientBalanceError(AppError):
    pass


class WithdrawalNotAllowedError(AppError):
    pass


class InvalidAmountError(AppError):
    pass