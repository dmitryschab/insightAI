using System.ComponentModel;
using Microsoft.SemanticKernel;
using InsightAI.API.Data;
using InsightAI.API.Models;
using Microsoft.EntityFrameworkCore;

namespace InsightAI.API.Plugins;

/// <summary>
/// Semantic Kernel plugin for document operations.
/// Provides functions that the AI can call to interact with documents.
/// </summary>
public class DocumentPlugin
{
    private readonly ApplicationDbContext _context;
    private readonly ILogger<DocumentPlugin> _logger;
    private readonly HttpClient _httpClient;
    private readonly string _pythonApiUrl;

    public DocumentPlugin(
        ApplicationDbContext context,
        ILogger<DocumentPlugin> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _context = context;
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("PythonAPI");
        _pythonApiUrl = configuration["PythonApiUrl"] ?? "http://backend-python:8000";
    }

    [KernelFunction("search_documents")]
    [Description("Search for information in uploaded PDF documents using semantic search. Returns relevant text chunks from documents.")]
    public async Task<string> SearchDocuments(
        [Description("The search query or question to find relevant information")] string query,
        [Description("Number of results to return (default: 5)")] int topK = 5)
    {
        try
        {
            _logger.LogInformation("Searching documents for: {Query}", query);

            var requestData = new
            {
                query = query,
                top_k = topK,
                provider = "ollama"
            };

            var response = await _httpClient.PostAsJsonAsync($"{_pythonApiUrl}/api/search", requestData);
            response.EnsureSuccessStatusCode();

            var results = await response.Content.ReadFromJsonAsync<List<SearchResultDto>>();

            if (results == null || results.Count == 0)
            {
                return "No relevant information found in the documents.";
            }

            // Format results
            var formattedResults = results.Select((r, idx) =>
            {
                var doc = _context.Documents.FirstOrDefault(d => d.Id.ToString() == r.DocumentId);
                var fileName = doc?.FileName ?? "Unknown";
                var similarity = (r.Similarity * 100).ToString("F1");

                return $"[Result {idx + 1}] From: {fileName} (Chunk {r.ChunkIndex}, Relevance: {similarity}%)\n{r.Content}";
            });

            return string.Join("\n\n---\n\n", formattedResults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error searching documents");
            return $"Error searching documents: {ex.Message}";
        }
    }

    [KernelFunction("list_documents")]
    [Description("List all uploaded documents with their status, size, and metadata. Use this to see what documents are available.")]
    public async Task<string> ListDocuments()
    {
        try
        {
            var documents = await _context.Documents
                .OrderByDescending(d => d.UploadedAt)
                .ToListAsync();

            if (!documents.Any())
            {
                return "No documents have been uploaded yet.";
            }

            var statusEmoji = new Dictionary<string, string>
            {
                ["completed"] = "✅",
                ["processing"] = "⏳",
                ["failed"] = "❌",
                ["pending"] = "⏸️"
            };

            var documentList = documents.Select(doc =>
            {
                var emoji = statusEmoji.GetValueOrDefault(doc.Status, "❓");
                var sizeMB = (doc.FileSize / (1024.0 * 1024.0)).ToString("F2");
                var uploadTime = doc.UploadedAt.ToString("yyyy-MM-dd HH:mm");

                return $"{emoji} {doc.FileName} ({sizeMB} MB, {doc.ChunkCount} chunks, uploaded {uploadTime})";
            });

            return "Available documents:\n- " + string.Join("\n- ", documentList);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error listing documents");
            return $"Error listing documents: {ex.Message}";
        }
    }

    [KernelFunction("get_document_stats")]
    [Description("Get statistics about the document collection including total count, size, and processing status.")]
    public async Task<string> GetDocumentStats()
    {
        try
        {
            var totalDocs = await _context.Documents.CountAsync();
            var completedDocs = await _context.Documents.CountAsync(d => d.Status == "completed");
            var processingDocs = await _context.Documents.CountAsync(d => d.Status == "processing");
            var failedDocs = await _context.Documents.CountAsync(d => d.Status == "failed");

            var documents = await _context.Documents.ToListAsync();
            var totalSizeMB = (documents.Sum(d => d.FileSize) / (1024.0 * 1024.0));
            var totalChunks = documents.Sum(d => d.ChunkCount);
            var avgChunksPerDoc = totalDocs > 0 ? (totalChunks / (double)totalDocs) : 0;

            return $@"Document Collection Statistics:
- Total documents: {totalDocs}
- Completed: {completedDocs} | Processing: {processingDocs} | Failed: {failedDocs}
- Total size: {totalSizeMB:F2} MB
- Total chunks: {totalChunks}
- Average chunks per document: {avgChunksPerDoc:F1}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting document stats");
            return $"Error getting statistics: {ex.Message}";
        }
    }

    [KernelFunction("get_document_by_name")]
    [Description("Get detailed information about a specific document by its filename.")]
    public async Task<string> GetDocumentByName(
        [Description("The filename of the document to retrieve")] string fileName)
    {
        try
        {
            var document = await _context.Documents
                .FirstOrDefaultAsync(d => d.FileName.Contains(fileName));

            if (document == null)
            {
                return $"Document '{fileName}' not found.";
            }

            var sizeMB = (document.FileSize / (1024.0 * 1024.0)).ToString("F2");
            var uploadTime = document.UploadedAt.ToString("yyyy-MM-dd HH:mm:ss");

            return $@"Document Details:
- Name: {document.FileName}
- Status: {document.Status}
- Size: {sizeMB} MB
- Content Type: {document.ContentType}
- Chunks: {document.ChunkCount}
- Uploaded: {uploadTime}
- ID: {document.Id}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting document by name");
            return $"Error retrieving document: {ex.Message}";
        }
    }
}

public class SearchResultDto
{
    public string ChunkId { get; set; } = string.Empty;
    public string DocumentId { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public int ChunkIndex { get; set; }
    public double Similarity { get; set; }
    public string? Metadata { get; set; }
}
