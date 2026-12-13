import asyncio
import logging
from itertools import batched

from domain.entity.analysis import AnalysisInput
from domain.interfaces import ContentAnalyzer
from infrastructure.db import config
from repository.postgres import analysis_jobs

log = logging.getLogger(__name__)

ANALYSIS_TIMEOUT_SECONDS = 30


async def analyze_batch(model: ContentAnalyzer) -> bool:
    ids = await analysis_jobs.due_ids(config.analysis_batch_size)
    for group in batched(ids, config.analysis_request_size, strict=False):
        jobs = await analysis_jobs.claim(group)
        if not jobs:
            continue

        inputs = [
            AnalysisInput(i, job.title, job.content)
            for i, job in enumerate(jobs, 1)
        ]
        results = {}
        try:
            async with asyncio.timeout(ANALYSIS_TIMEOUT_SECONDS):
                answers = await model.analyze(inputs)
            results = {jobs[item.id - 1].id: item for item in answers}
        except Exception as error:
            log.warning("Analysis failed: %s", type(error).__name__)

        await analysis_jobs.finish(jobs, results)
    return bool(ids)
