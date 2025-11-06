using Microsoft.AspNetCore.Mvc;
using InsightAI.API.Services;

namespace InsightAI.API.Controllers;

[ApiController]
[Route("api/[controller]")]
public class AgentController : ControllerBase
{
    private readonly SemanticKernelService _kernelService;
    private readonly ILogger<AgentController> _logger;

    public AgentController(
        SemanticKernelService kernelService,
        ILogger<AgentController> logger)
    {
        _kernelService = kernelService;
        _logger = logger;
    }

    /// <summary>
    /// Chat with the Semantic Kernel agent.
    /// The agent will automatically use available plugins to answer questions.
    /// </summary>
    [HttpPost("chat")]
    public async Task<ActionResult<AgentChatResponse>> Chat([FromBody] AgentChatRequest request)
    {
        try
        {
            _logger.LogInformation("Received SK agent chat request: {Message}", request.Message);

            var response = await _kernelService.ChatAsync(
                request.Message,
                request.ConversationHistory
            );

            return Ok(new AgentChatResponse
            {
                Answer = response.Answer,
                FunctionsUsed = response.FunctionsUsed,
                Model = response.Model
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in agent chat");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get information about the Semantic Kernel and its plugins.
    /// </summary>
    [HttpGet("info")]
    public ActionResult<AgentInfoResponse> GetInfo()
    {
        try
        {
            var kernelInfo = _kernelService.GetKernelInfo();

            return Ok(new AgentInfoResponse
            {
                Name = "InsightAI Semantic Kernel Agent",
                Description = "Microsoft Semantic Kernel-powered agent for document analysis",
                Framework = "Semantic Kernel",
                Model = "Ollama (qwen2.5:7b)",
                Capabilities = new List<string>
                {
                    "Semantic search across documents",
                    "List and browse documents",
                    "Get document statistics",
                    "Automatic function calling",
                    "Multi-step reasoning"
                },
                Plugins = kernelInfo.Plugins,
                TotalFunctions = kernelInfo.TotalFunctions
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting agent info");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class AgentChatRequest
{
    public string Message { get; set; } = string.Empty;
    public List<ChatMessageDto>? ConversationHistory { get; set; }
}

public class AgentChatResponse
{
    public string Answer { get; set; } = string.Empty;
    public List<string> FunctionsUsed { get; set; } = new();
    public string Model { get; set; } = string.Empty;
}

public class AgentInfoResponse
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Framework { get; set; } = string.Empty;
    public string Model { get; set; } = string.Empty;
    public List<string> Capabilities { get; set; } = new();
    public List<PluginInfo> Plugins { get; set; } = new();
    public int TotalFunctions { get; set; }
}
