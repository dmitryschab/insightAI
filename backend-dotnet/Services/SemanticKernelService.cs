using Microsoft.SemanticKernel;
using Microsoft.SemanticKernel.ChatCompletion;
using Microsoft.SemanticKernel.Connectors.OpenAI;
using InsightAI.API.Plugins;
using InsightAI.API.Data;

namespace InsightAI.API.Services;

/// <summary>
/// Service for Semantic Kernel AI orchestration.
/// Manages the kernel, plugins, and chat completions.
/// </summary>
public class SemanticKernelService
{
    private readonly Kernel _kernel;
    private readonly IChatCompletionService _chatCompletion;
    private readonly ILogger<SemanticKernelService> _logger;

    public SemanticKernelService(
        ApplicationDbContext context,
        ILogger<SemanticKernelService> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;

        // Build kernel
        var builder = Kernel.CreateBuilder();

        // Note: For Ollama integration, we'll call the Python backend which has Ollama support
        // For now, we'll demonstrate SK architecture without actual LLM calls
        // In production, you'd use: builder.AddOpenAIChatCompletion(modelId, apiKey)
        // or configure Ollama via HTTP connector

        // Create a logger factory for the plugin
        var loggerFactory = LoggerFactory.Create(b => b.AddConsole());
        var documentPluginLogger = loggerFactory.CreateLogger<DocumentPlugin>();

        _kernel = builder.Build();

        // Register plugins
        var documentPlugin = new DocumentPlugin(context,
            documentPluginLogger,
            httpClientFactory,
            configuration);

        _kernel.Plugins.AddFromObject(documentPlugin, "DocumentPlugin");

        // Note: We're not using IChatCompletionService here because we'll call Python backend for LLM
        _chatCompletion = null!; // Will use Python backend instead

        _logger.LogInformation("Semantic Kernel initialized with {PluginCount} plugins",
            _kernel.Plugins.Count);
    }

    /// <summary>
    /// Chat with the AI using Semantic Kernel plugins.
    /// This demonstrates SK plugin architecture - plugins can be called directly.
    /// For full LLM integration, configure an LLM service in the kernel builder.
    /// </summary>
    public async Task<AgentResponse> ChatAsync(string userMessage, List<ChatMessageDto>? history = null)
    {
        try
        {
            _logger.LogInformation("Processing SK plugin demo request: {Message}", userMessage);

            // Simple demo: detect intent and call appropriate plugin function
            var functionsUsed = new List<string>();
            var answer = "";

            var messageLower = userMessage.ToLower();

            // Get the plugin
            var documentPlugin = _kernel.Plugins["DocumentPlugin"];

            if (messageLower.Contains("list") || messageLower.Contains("show") || messageLower.Contains("what documents"))
            {
                // Call list_documents function
                var func = documentPlugin["list_documents"];
                var result = await _kernel.InvokeAsync(func);
                answer = result.GetValue<string>() ?? "No result";
                functionsUsed.Add("list_documents");
            }
            else if (messageLower.Contains("stats") || messageLower.Contains("statistics") || messageLower.Contains("how many"))
            {
                // Call get_document_stats function
                var func = documentPlugin["get_document_stats"];
                var result = await _kernel.InvokeAsync(func);
                answer = result.GetValue<string>() ?? "No result";
                functionsUsed.Add("get_document_stats");
            }
            else if (messageLower.Contains("search") || messageLower.Contains("find"))
            {
                // Call search_documents function with the query
                var func = documentPlugin["search_documents"];
                var arguments = new KernelArguments
                {
                    ["query"] = userMessage,
                    ["topK"] = 5
                };
                var result = await _kernel.InvokeAsync(func, arguments);
                answer = result.GetValue<string>() ?? "No results found";
                functionsUsed.Add("search_documents");
            }
            else
            {
                answer = @"I'm a Semantic Kernel demo agent. I can help you with:
- List documents: 'What documents do I have?'
- Get statistics: 'Show me document statistics'
- Search: 'Search for information about [topic]'

For full conversational AI, the Python LangChain agent provides natural language understanding.";
            }

            _logger.LogInformation("SK plugin call completed successfully");

            return new AgentResponse
            {
                Answer = answer,
                FunctionsUsed = functionsUsed,
                Model = "Semantic Kernel (Plugin Architecture Demo)"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in SK plugin call");
            return new AgentResponse
            {
                Answer = $"I encountered an error: {ex.Message}",
                FunctionsUsed = new List<string>(),
                Model = "Semantic Kernel"
            };
        }
    }

    /// <summary>
    /// Get information about available plugins and functions.
    /// </summary>
    public KernelInfo GetKernelInfo()
    {
        var plugins = new List<PluginInfo>();

        foreach (var plugin in _kernel.Plugins)
        {
            var functions = plugin.Select(f => new FunctionInfo
            {
                Name = f.Name,
                Description = f.Description
            }).ToList();

            plugins.Add(new PluginInfo
            {
                Name = plugin.Name,
                Description = plugin.Description ?? "No description",
                Functions = functions
            });
        }

        return new KernelInfo
        {
            Plugins = plugins,
            TotalFunctions = plugins.Sum(p => p.Functions.Count)
        };
    }
}

public class AgentResponse
{
    public string Answer { get; set; } = string.Empty;
    public List<string> FunctionsUsed { get; set; } = new();
    public string Model { get; set; } = string.Empty;
}

public class ChatMessageDto
{
    public string Role { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
}

public class KernelInfo
{
    public List<PluginInfo> Plugins { get; set; } = new();
    public int TotalFunctions { get; set; }
}

public class PluginInfo
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public List<FunctionInfo> Functions { get; set; } = new();
}

public class FunctionInfo
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}
