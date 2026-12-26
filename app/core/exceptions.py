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

class DuplicateIdentityNumberError(AppError):
    pass

class DuplicateUsernameError(AppError):
    pass

class MemberNotFoundError(AppError):
    pass

class MemberAlreadyProcessedError(AppError):
    pass

class InvalidCredentialsError(AppError):
    status_code = 401

class SavingsRequestNotFoundError(AppError):
    pass

class SavingsRequestAlreadyProcessedError(AppError):
    pass

class SelfApprovalNotAllowedError(AppError):
    pass

class UserNotFoundError(AppError):
    pass

class RoleNotFoundError(AppError):
    pass

class RoleAlreadyAssignedError(AppError):
    pass

class RoleNotAssignedError(AppError):
    pass

class LastSuperadminError(AppError):
    pass

class DkmGroupNotFoundError(AppError):
    pass