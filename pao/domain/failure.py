from enum import Enum


class FailureClass(Enum):
    UNDERSTANDING = "understanding"
    PLANNING = "planning"
    TOOL = "tool"
    POLICY = "policy"
    EXECUTION = "execution"
    VERIFICATION = "verification"
    EVIDENCE = "evidence"
    MEMORY = "memory"
    MODEL = "model"
    EXTERNAL = "external"
