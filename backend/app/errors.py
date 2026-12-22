"""Errors we expect and can show to the user. The API always answers {"error": {"code", "message", "details"?}}."""


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details

    def body(self) -> dict:
        error = {"code": self.code, "message": self.message}
        if self.details:
            error["details"] = self.details
        return {"error": error}


def bad_request(message, details=None): return AppError(400, "BAD_REQUEST", message, details)
def unauthorized(message="Please sign in to continue"): return AppError(401, "UNAUTHORIZED", message)
def forbidden(message="You are not allowed to do that"): return AppError(403, "FORBIDDEN", message)
def not_found(what="Resource"): return AppError(404, "NOT_FOUND", f"{what} not found")
def conflict(message): return AppError(409, "CONFLICT", message)
def unprocessable(message, details=None): return AppError(422, "VALIDATION_ERROR", message, details)
def rate_limited(message="Too many attempts. Please try again in a few minutes."): return AppError(429, "RATE_LIMITED", message)
