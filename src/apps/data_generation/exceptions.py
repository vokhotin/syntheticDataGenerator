from core.exceptions import BaseDataGenerationError, BaseGenerationLimitError


class DataGenerationError(BaseDataGenerationError):
    pass


class DDLParseError(DataGenerationError):
    pass


class GenerationLimitError(BaseGenerationLimitError):
    pass


class SchemaApplyError(DataGenerationError):
    pass
