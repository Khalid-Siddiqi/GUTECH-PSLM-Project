"""Exception types. Anything derived from PipelineError marks ONE file as failed in the QC report."""


class PipelineError(Exception):
    """Base class for expected, reportable pipeline failures."""


class LFSPointerError(PipelineError):
    """The .dta file is a Git LFS pointer (a ~130-byte text stub), not real data."""


class PipelineAssertionError(PipelineError, AssertionError):
    """A data assertion required by the Phase 1 spec failed (hhcode formula, unique prcode, ...)."""


class ConfigError(PipelineError):
    """A YAML config file is malformed."""
