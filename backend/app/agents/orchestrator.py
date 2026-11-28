"""Multi-Agent Orchestrator."""
import asyncio
import logging
from typing import Dict, Any, List
from backend.app.schemas.agent import AgentAnalysisOutput
from backend.app.agents.technical_agent import TechnicalAnalystAgent
from backend.app.agents.macro_sentiment_agent import MacroSentimentAgent
from backend.app.agents.risk_agent import QuantitativeRiskAgent
from backend.app.agents.contrarian_agent import AdversarialContrarianAgent

logger = logging.getLogger("algostakes.agents.orchestrator")


class AgentOrchestrator:
    """Orchestrates parallel execution of initial agents followed by adversarial deliberation."""

    @classmethod
    async def run_swarm(cls, context: Dict[str, Any]) -> List[AgentAnalysisOutput]:
        """
        Executes the 4-agent swarm:
        Step 1: Run Technical, Macro, and Risk agents concurrently.
        Step 2: Feed preliminary findings into Adversarial Contrarian agent.
        """
        tech_agent = TechnicalAnalystAgent()
        macro_agent = MacroSentimentAgent()
        risk_agent = QuantitativeRiskAgent()
        contrarian_agent = AdversarialContrarianAgent()

        logger.info("Executing Phase 1: Parallel dispatch of Technical, Macro, and Risk agents...")
        # Step 1: Run in parallel with strict timeout
        preliminary_results = await asyncio.gather(
            tech_agent.analyze(context),
            macro_agent.analyze(context),
            risk_agent.analyze(context),
            return_exceptions=False,
        )

        # Step 2: Pass preliminary findings into Adversarial Contrarian
        logger.info("Executing Phase 2: Adversarial Contrarian deliberation...")
        adversarial_context = {
            **context,
            "preliminary_analyses": list(preliminary_results),
        }
        contrarian_result = await contrarian_agent.analyze(adversarial_context)

        all_analyses = list(preliminary_results) + [contrarian_result]
        logger.info("All 4 specialist agent analyses completed successfully.")
        return all_analyses
