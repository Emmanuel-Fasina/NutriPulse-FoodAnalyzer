class FoodAppError(Exception):
    pass

class InvalidBarcodeError(FoodAppError):
    pass

class ProductNotFoundError(FoodAppError):
    pass

class APIConnectionError(FoodAppError):
    pass

class IncompleteDataError(FoodAppError):
    pass

class GeminiAPIError(FoodAppError):
    pass

class APIHTTPError(FoodAppError):
    pass
