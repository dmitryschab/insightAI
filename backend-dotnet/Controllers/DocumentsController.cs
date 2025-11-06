using InsightAI.API.Data;
using InsightAI.API.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace InsightAI.API.Controllers;

[ApiController]
[Route("api/[controller]")]
public class DocumentsController : ControllerBase
{
    private readonly ApplicationDbContext _context;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<DocumentsController> _logger;
    private readonly IServiceScopeFactory _serviceScopeFactory;

    public DocumentsController(
        ApplicationDbContext context,
        IHttpClientFactory httpClientFactory,
        ILogger<DocumentsController> logger,
        IServiceScopeFactory serviceScopeFactory)
    {
        _context = context;
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _serviceScopeFactory = serviceScopeFactory;
    }

    [HttpGet]
    public async Task<ActionResult<IEnumerable<Document>>> GetDocuments()
    {
        return await _context.Documents
            .OrderByDescending(d => d.UploadedAt)
            .ToListAsync();
    }

    [HttpGet("{id}")]
    public async Task<ActionResult<Document>> GetDocument(Guid id)
    {
        var document = await _context.Documents
            .Include(d => d.Chunks)
            .FirstOrDefaultAsync(d => d.Id == id);

        if (document == null)
        {
            return NotFound();
        }

        return document;
    }

    [HttpPost("upload")]
    public async Task<ActionResult<Document>> UploadDocument(IFormFile file)
    {
        if (file == null || file.Length == 0)
        {
            return BadRequest("No file uploaded");
        }

        var allowedExtensions = new[] { ".txt", ".md", ".pdf" };
        var extension = Path.GetExtension(file.FileName).ToLowerInvariant();

        if (!allowedExtensions.Contains(extension))
        {
            return BadRequest($"File type not supported. Allowed types: {string.Join(", ", allowedExtensions)}");
        }

        var document = new Document
        {
            Id = Guid.NewGuid(),
            FileName = file.FileName,
            ContentType = file.ContentType,
            FileSize = file.Length,
            UploadedAt = DateTime.UtcNow,
            Status = "pending"
        };

        // Save file temporarily (in production, use cloud storage)
        var uploadsPath = Path.Combine(Directory.GetCurrentDirectory(), "uploads");
        Directory.CreateDirectory(uploadsPath);

        var filePath = Path.Combine(uploadsPath, $"{document.Id}_{file.FileName}");
        document.FilePath = filePath;

        using (var stream = new FileStream(filePath, FileMode.Create))
        {
            await file.CopyToAsync(stream);
        }

        _context.Documents.Add(document);
        await _context.SaveChangesAsync();

        // Trigger processing in Python service (async)
        _ = Task.Run(async () => await ProcessDocumentAsync(document.Id));

        return CreatedAtAction(nameof(GetDocument), new { id = document.Id }, document);
    }

    [HttpDelete("{id}")]
    public async Task<IActionResult> DeleteDocument(Guid id)
    {
        var document = await _context.Documents.FindAsync(id);
        if (document == null)
        {
            return NotFound();
        }

        // Delete file
        if (System.IO.File.Exists(document.FilePath))
        {
            System.IO.File.Delete(document.FilePath);
        }

        _context.Documents.Remove(document);
        await _context.SaveChangesAsync();

        return NoContent();
    }

    private async Task ProcessDocumentAsync(Guid documentId)
    {
        // Create a new scope for background processing to avoid DbContext disposal issues
        using var scope = _serviceScopeFactory.CreateScope();
        var context = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var client = _httpClientFactory.CreateClient("PythonAPI");

        try
        {
            var document = await context.Documents.FindAsync(documentId);
            if (document == null) return;

            document.Status = "processing";
            await context.SaveChangesAsync();

            using var content = new MultipartFormDataContent();
            content.Add(new StringContent(documentId.ToString()), "document_id");
            content.Add(new StringContent(document.FilePath), "file_path");

            var response = await client.PostAsync("/api/process-document", content);

            if (response.IsSuccessStatusCode)
            {
                document.Status = "completed";
                document.ChunkCount = await GetChunkCountFromResponse(response);
                _logger.LogInformation("Document {DocumentId} processed successfully", documentId);
            }
            else
            {
                document.Status = "failed";
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Failed to process document {DocumentId}: {Error}", documentId, errorContent);
            }

            await context.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing document {DocumentId}", documentId);

            try
            {
                var document = await context.Documents.FindAsync(documentId);
                if (document != null)
                {
                    document.Status = "failed";
                    await context.SaveChangesAsync();
                }
            }
            catch (Exception innerEx)
            {
                _logger.LogError(innerEx, "Failed to update document status for {DocumentId}", documentId);
            }
        }
    }

    private async Task<int> GetChunkCountFromResponse(HttpResponseMessage response)
    {
        try
        {
            var responseText = await response.Content.ReadAsStringAsync();
            var jsonDoc = System.Text.Json.JsonDocument.Parse(responseText);
            if (jsonDoc.RootElement.TryGetProperty("chunks_processed", out var chunksElement))
            {
                return chunksElement.GetInt32();
            }
        }
        catch
        {
            // Ignore parsing errors
        }
        return 0;
    }

    [HttpGet("{id}/download")]
    public async Task<IActionResult> DownloadDocument(Guid id)
    {
        var document = await _context.Documents.FindAsync(id);

        if (document == null)
        {
            return NotFound();
        }

        if (!System.IO.File.Exists(document.FilePath))
        {
            return NotFound("File not found on server");
        }

        var fileBytes = await System.IO.File.ReadAllBytesAsync(document.FilePath);
        return File(fileBytes, document.ContentType, document.FileName);
    }

    [HttpGet("{id}/view")]
    public async Task<IActionResult> ViewDocument(Guid id)
    {
        var document = await _context.Documents.FindAsync(id);

        if (document == null)
        {
            return NotFound();
        }

        if (!System.IO.File.Exists(document.FilePath))
        {
            return NotFound("File not found on server");
        }

        var fileBytes = await System.IO.File.ReadAllBytesAsync(document.FilePath);

        // Explicitly set Content-Disposition to inline for browser viewing
        Response.Headers["Content-Disposition"] = $"inline; filename=\"{document.FileName}\"";

        // Ensure correct content type for PDFs
        var contentType = document.ContentType;
        if (document.FileName.EndsWith(".pdf", StringComparison.OrdinalIgnoreCase))
        {
            contentType = "application/pdf";
        }

        return File(fileBytes, contentType);
    }
}
