"""Application exceptions. All features raise these from `app.core.lib`."""


class AppError(Exception):
    """Base error for the API. `status_code`, `code` and `message` go to the response."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.__class__.__doc__ or self.code
        super().__init__(self.message)


class BadRequestError(AppError):
    """The request is not valid."""

    status_code = 400
    code = "bad_request"


class NotFoundError(AppError):
    """The requested item does not exist."""

    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    """The data did not pass validation."""

    status_code = 422
    code = "validation_error"


class UnsupportedMediaTypeError(AppError):
    """The file type is not supported."""

    status_code = 415
    code = "unsupported_media_type"


class ModelNotLoadedError(AppError):
    """The model is not available."""

    status_code = 503
    code = "model_not_loaded"


class ConfigurationError(AppError):
    """The app configuration is not valid."""

    status_code = 500
    code = "configuration_error"
