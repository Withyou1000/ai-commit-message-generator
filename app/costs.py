from app.schemas import CostEstimate, TokenUsage


def estimate_cost(
    usage: TokenUsage,
    input_price_per_1m: float,
    output_price_per_1m: float,
) -> CostEstimate:
    # OpenAI 价格通常按每 100 万 token 计价，所以这里把 token 数换算成美元。
    input_cost = usage.input_tokens / 1_000_000 * input_price_per_1m
    output_cost = usage.output_tokens / 1_000_000 * output_price_per_1m
    return CostEstimate(
        input_cost_usd=round(input_cost, 8),
        output_cost_usd=round(output_cost, 8),
        total_cost_usd=round(input_cost + output_cost, 8),
    )
