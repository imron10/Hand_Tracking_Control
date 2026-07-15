"""
Custom exception hierarchy for the Hand Tracking App.

Defines application-specific exceptions used across all components
to provide meaningful error context and structured error handling.
"""


class HandTrackingError(Exception):
    """
    Base exception for all hand tracking application errors.

    All custom exceptions in this application inherit from this class,
    allowing callers to catch any application-specific error with a
    single except clause.
    """


class CameraNotFoundError(HandTrackingError):
    """
    Raised when the requested camera device cannot be found or accessed.

    This exception is raised by CameraManager when the specified camera
    index does not correspond to an available device. The message should
    include the camera index and any OS-level error code.
    """


class CameraTimeoutError(HandTrackingError):
    """
    Raised when camera initialization exceeds the allowed timeout.

    This exception is raised by CameraManager when opening a camera
    connection takes longer than the configured timeout (default: 3s).
    The application should exit cleanly when this is raised.
    """


class ConfigValidationWarning(UserWarning):
    """
    Warning issued when a configuration value is outside its valid range.

    ConfigLoader issues this warning (via the warnings module) when it
    encounters a config field with an out-of-range value. The invalid
    value is replaced with the field's default, and processing continues.
    The warning message should name the parameter and the invalid value.
    """
