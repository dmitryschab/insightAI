# PDF Citation System Documentation

## Overview

The InsightAI citation system allows users to click on citations in AI-generated responses and immediately view the exact page in the source PDF document where the information came from.

## How It Works

### 1. Citation Generation (Backend)

**Location:** `/backend-python/app/services/agent_service.py`

When the AI agent searches documents, it generates citations in this format:
```
[Source: filename.pdf, Chunk X, Page Y, DocID: uuid]
```

Example:
```
[Source: Q4_Report.pdf, Chunk 5, Page 12, DocID: 123e4567-e89b-12d3-a456-426614174000]
```

### 2. Citation Parsing (Frontend)

**Location:** `/frontend/src/components/AgentChat.tsx`

The `formatMessageWithCitations` function:
- Detects citation patterns in agent responses
- Converts them to clickable `<span>` elements
- Attaches click handlers with document metadata

### 3. Citation Click Handling

**Location:** `/frontend/src/components/AgentChat.tsx` - `handleCitationClick` function

When a user clicks a citation:
1. Extracts document ID, filename, and page number
2. Searches the loaded documents list
3. Opens the PDF viewer modal with the specific page

### 4. PDF Viewing

**Location:** `/frontend/src/components/PDFViewer.tsx`

The PDF viewer:
- Fetches the PDF from `/api/documents/{id}/view`
- Renders it using `react-pdf` library
- Jumps to the specified page
- Provides zoom and navigation controls

## Visual Indicators

### Citations Appearance
- **Yellow gradient background** with document icon (📄)
- **Bold text** for visibility
- **Pointer cursor** on hover
- **Scale animation** and shadow on hover
- **Active state** visual feedback on click

### PDF Viewer Modal
- **Dark overlay** (85% opacity) with blur effect
- **High z-index** (999999) to appear above all content
- **Smooth animations** for opening/closing
- **Large modal** (90% of viewport) for comfortable viewing
- **ESC key** support for closing

## Debugging

### Enable Console Logging

The system includes extensive console logging. Open your browser's developer console (F12) to see:

#### Citation Click Logs
```
===== CITATION CLICK =====
Citation clicked: { filename, chunkNum, pageNum, docId }
Available documents: [...]
Document found: {...}
Opening PDF viewer with page: X
PDF viewer state updated
```

#### PDF Viewer Logs
```
===== PDF VIEWER RENDERED =====
Props: { documentId, filename, pageNumber }
===== PDF FETCH START =====
PDF URL: http://localhost:5000/api/documents/{id}/view
Response status: 200
Blob size: X bytes
PDF data set successfully
===== PDF FETCH SUCCESS =====
```

### Common Issues and Solutions

#### Issue 1: "PDF never previewed, only download prompt"

**Possible Causes:**
1. PDFViewer modal not rendering
2. Citation click handler not attached
3. Documents list is empty

**Debug Steps:**
1. Open console and click a citation
2. Check if you see "===== CITATION CLICK =====" log
3. Check "Available documents" - should show your PDFs
4. Check if "Document found" appears
5. Check if "PDF viewer state updated" appears
6. Look for "===== PDF VIEWER RENDERED =====" log

**Solutions:**
- If no "CITATION CLICK" log: Citation click handler not attached properly
- If "Available documents" is empty: Documents not loaded from API
- If "Document not found": Mismatch between citation filename and actual document
- If "PDF VIEWER RENDERED" never appears: React state not updating

#### Issue 2: "Citation not clickable"

**Possible Causes:**
1. Citation format not matching regex pattern
2. HTML escaping issues
3. CSS preventing clicks

**Debug Steps:**
1. Inspect the citation element in browser DevTools
2. Check if it has the `citation` class
3. Check if `onclick` attribute is present
4. Verify `cursor: pointer` in computed styles

**Solutions:**
- Check citation format matches: `Source: X, Chunk Y, Page Z, DocID: W`
- Ensure `window.handleCitationClick` is defined (check console)

#### Issue 3: "PDF viewer opens but PDF doesn't load"

**Possible Causes:**
1. CORS issues
2. Backend not serving PDF correctly
3. Invalid document ID
4. Network errors

**Debug Steps:**
1. Check console for "===== PDF FETCH ERROR =====" logs
2. Check Network tab in DevTools for the `/api/documents/{id}/view` request
3. Verify response status is 200
4. Check Content-Type header is `application/pdf`
5. Verify Content-Disposition is `inline`

**Solutions:**
- CORS: Ensure backend CORS policy allows localhost:3000
- 404 errors: Document ID mismatch or file deleted
- Network errors: Backend service not running

## Testing the System

### 1. Upload a PDF Document
1. Go to the Documents page
2. Upload a test PDF
3. Wait for processing to complete

### 2. Ask the AI Agent
1. Go to the Agent Chat page
2. Ask: "What information is in my document?"
3. The agent should return a response with citations

### 3. Click a Citation
1. Click on any highlighted citation (yellow background with 📄 icon)
2. You should see:
   - Cursor changes to "wait" briefly
   - PDF viewer modal opens immediately
   - PDF loads and displays the correct page
   - Navigation controls appear at the bottom

### 4. Verify Navigation
1. Use the ◄ ► buttons to navigate pages
2. Use the + - buttons to zoom
3. Press ESC or click X to close
4. Click outside the modal to close

## Architecture

```
User Question
     ↓
AI Agent Search
     ↓
Generate Citations → [Source: file, Chunk X, Page Y, DocID: uuid]
     ↓
Format Message → Parse citations → Create clickable <span>
     ↓
User Clicks Citation
     ↓
handleCitationClick → Find document in list
     ↓
Open PDFViewer Modal → Fetch PDF from API
     ↓
Render with react-pdf → Jump to page
```

## API Endpoints

### View PDF (for inline display)
```
GET /api/documents/{id}/view
Response Headers:
  Content-Type: application/pdf
  Content-Disposition: inline; filename="document.pdf"
```

### Download PDF
```
GET /api/documents/{id}/download
Response Headers:
  Content-Type: application/pdf
  Content-Disposition: attachment; filename="document.pdf"
```

### List Documents
```
GET /api/documents
Response: Array of document metadata including ID and filename
```

## Dependencies

### Frontend
- `react-pdf` (v7.7.0) - PDF rendering
- `pdfjs-dist` (v3.11.174) - PDF.js library

### Backend
- .NET Core Web API - Document serving
- Python + LangChain - Citation generation
- PostgreSQL - Document and chunk metadata storage

## Configuration

### CORS (backend-dotnet/Program.cs)
```csharp
builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowFrontend", policy =>
    {
        policy.WithOrigins("http://localhost:3000", "http://localhost:3001")
              .AllowAnyHeader()
              .AllowAnyMethod();
    });
});
```

### PDF.js Worker (frontend/src/components/PDFViewer.tsx)
```typescript
pdfjs.GlobalWorkerOptions.workerSrc =
  `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;
```

## Future Enhancements

- [ ] Highlight exact text within the page
- [ ] Support for non-PDF documents (text, markdown)
- [ ] Citation export functionality
- [ ] Citation history/bookmarks
- [ ] Mobile-responsive PDF viewer
- [ ] Offline PDF caching
- [ ] Citation annotations

## Troubleshooting Commands

### Check if backend is running
```bash
curl http://localhost:5000/api/documents
```

### Check if PDF endpoint works
```bash
curl -I http://localhost:5000/api/documents/{id}/view
# Should return: Content-Disposition: inline
```

### Check frontend build
```bash
cd frontend
npm start
# Should open on http://localhost:3000
```

### Clear browser cache
Sometimes old JavaScript files cause issues. Hard refresh:
- Chrome/Edge: Ctrl+Shift+R (Windows) or Cmd+Shift+R (Mac)
- Firefox: Ctrl+F5 (Windows) or Cmd+Shift+R (Mac)

## Support

If you're still experiencing issues:
1. Check all console logs (browser console + backend logs)
2. Verify all services are running (frontend, .NET backend, Python backend)
3. Ensure documents are uploaded and processed successfully
4. Test with a simple, small PDF first
5. Check network connectivity between services
