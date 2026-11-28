"""Custom Typed Domain Exceptions."""

class AlgoStakesException(Exception):
    """Base exception for AlgoStakes domain errors."""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class MarketDataUnavailableError(AlgoStakesException):
    """Raised when external market data cannot be retrieved and no cache is valid."""
    def __init__(self, message: str):
        super().__init__(message, code="MARKET_DATA_UNAVAILABLE")


class AgentExecutionError(AlgoStakesException):
    """Raised when an AI specialist agent execution fails and cannot be recovered."""
    def __init__(self, agent_role: str, details: str):
        super().__init__(f"Agent [{agent_role}] execution failed: {details}", code="AGENT_EXECUTION_ERROR")


class BlockchainAnchorError(AlgoStakesException):
    """Raised when Algorand Testnet commitment transaction fails."""
    def __init__(self, message: str):
        super().__init__(message, code="BLOCKCHAIN_ANCHOR_ERROR")


class ForecastJobNotFoundError(AlgoStakesException):
    """Raised when a polled ForecastJob ID does not exist."""
    def __init__(self, job_id: str):
        super().__init__(f"Forecast job '{job_id}' was not found.", code="JOB_NOT_FOUND")
