from __future__ import annotations

from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler
from ai_hedge_funds.news_system.pipeline.validation_handler import ValidationHandler
from ai_hedge_funds.news_system.pipeline.dedup_handler import DeduplicationHandler
from ai_hedge_funds.news_system.pipeline.normalization_handler import NormalizationHandler
from ai_hedge_funds.news_system.pipeline.transform_handler import TransformHandler
from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore


def build_pipeline(dedup_store: IDedupStore) -> IProcessingHandler:
    validate = ValidationHandler()
    dedup = DeduplicationHandler(dedup_store)
    normalize = NormalizationHandler()
    transform = TransformHandler()

    validate.set_next(dedup)
    dedup.set_next(normalize)
    normalize.set_next(transform)

    return validate
