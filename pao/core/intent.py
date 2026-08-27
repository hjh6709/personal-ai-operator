from pao.domain.execution import AmbiguityAssessment, IntentResolution


def choose_resolution(assessment: AmbiguityAssessment) -> IntentResolution:
    if assessment.irreversible_or_high_impact or assessment.material:
        return IntentResolution.ASK_USER
    if assessment.safely_inferable:
        return IntentResolution.INFER
    if assessment.locally_observable:
        return IntentResolution.INSPECT
    if assessment.externally_verifiable:
        return IntentResolution.RESEARCH
    if assessment.reversible_low_impact:
        return IntentResolution.USE_REVERSIBLE_DEFAULT
    return IntentResolution.ASK_USER
