from rich.console import Console
from rich.table import Table
from newsagent.config import settings
from newsagent.database import set_config

console = Console()

PROVIDER_MODEL_ATTR = {
    "claude": ("anthropic_model", "claude-sonnet-4-6"),
    "openai": ("openai_model", "gpt-4o"),
    "deepseek": ("deepseek_model", "deepseek-chat"),
}


async def cmd_config(provider=None, model=None):
    """查看/修改配置"""
    if provider:
        valid = list(PROVIDER_MODEL_ATTR.keys())
        if provider not in valid:
            console.print(f"[red]无效 provider，可选: {', '.join(valid)}[/red]")
            return
        set_config("llm_provider", provider)
        settings.llm_provider = provider
        if model:
            attr, _ = PROVIDER_MODEL_ATTR[provider]
            set_config(attr, model)
            setattr(settings, attr, model)
            console.print(f"[green]已切换 LLM 为 {provider}，模型: {model}[/green]")
        else:
            console.print(f"[green]已切换 LLM 为 {provider}[/green]")
        return

    # 显示配置
    table = Table(title="⚙️ 当前配置")
    table.add_column("配置项")
    table.add_column("值")

    def mask_key(key: str) -> str:
        return f"{key[:8]}..." if key else "未设置"

    table.add_row("LLM Provider", settings.llm_provider)
    table.add_row("Anthropic Key", mask_key(settings.anthropic_api_key))
    table.add_row("Anthropic Base URL", settings.anthropic_base_url or "默认")
    table.add_row("Anthropic Model", settings.anthropic_model or "claude-sonnet-4-6")
    table.add_row("OpenAI Key", mask_key(settings.openai_api_key))
    table.add_row("OpenAI Base URL", settings.openai_base_url or "默认")
    table.add_row("OpenAI Model", settings.openai_model or "gpt-4o")
    table.add_row("DeepSeek Key", mask_key(settings.deepseek_api_key))
    table.add_row("DeepSeek Model", settings.deepseek_model or "deepseek-chat")
    table.add_row("微信 AppID", settings.wechat_appid or "未设置")
    console.print(table)
