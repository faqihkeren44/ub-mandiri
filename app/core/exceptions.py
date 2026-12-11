class AppError(Exception):
    """Base class untuk semua error bisnis aplikasi."""
    status_code = 400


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