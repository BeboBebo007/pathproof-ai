class PathProofError(Exception):
    pass


class PolicyViolationError(PathProofError):
    pass


class ApprovalRequiredError(PathProofError):
    pass


class RunClosedError(PathProofError):
    pass


class StorageError(PathProofError):
    pass


class RuntimeLimitError(PathProofError):
    pass
