from pipelines.base import Pipeline, StepUsage, TurnResult
from pipelines.direct import DirectPipeline
from pipelines.translatecall import TranslateThenCallPipeline
from pipelines.translator import Translator

PIPELINES = {"direct": DirectPipeline, "translate": TranslateThenCallPipeline}


def build_pipeline(name: str, runtime, language: str, translator: Translator | None = None) -> Pipeline:
    return PIPELINES[name](runtime, language, translator or Translator())
