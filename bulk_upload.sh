#!/bin/bash

# Bulk PDF Upload Script
# Uploads all PDFs from a folder to InsightAI backend

PDF_DIR="${1:-.}"
BACKEND_URL="${2:-http://localhost:8000/api/documents/upload}"
TIMEOUT="${3:-900}"  # 15 minutes default

echo "🚀 Bulk PDF Upload to InsightAI"
echo "================================"
echo "Directory: $PDF_DIR"
echo "Backend: $BACKEND_URL"
echo "Timeout: ${TIMEOUT}s (~$((TIMEOUT/60)) minutes)"
echo ""

# Count PDFs
pdf_count=$(find "$PDF_DIR" -maxdepth 1 -type f -iname "*.pdf" | wc -l)
if [ "$pdf_count" -eq 0 ]; then
    echo "❌ No PDF files found in $PDF_DIR"
    exit 1
fi

echo "Found $pdf_count PDF(s) to upload"
echo ""

# Upload each PDF
uploaded=0
failed=0
current=1

for pdf_file in "$PDF_DIR"/*.pdf; do
    if [ ! -f "$pdf_file" ]; then
        continue
    fi

    filename=$(basename "$pdf_file")
    filesize=$(stat -f%z "$pdf_file" 2>/dev/null || stat -c%s "$pdf_file" 2>/dev/null)
    filesize_mb=$((filesize / 1024 / 1024))

    echo "[$current/$pdf_count] Uploading: $filename ($filesize_mb MB)..."

    # Upload with long timeout
    response=$(curl -s -X POST "$BACKEND_URL" \
        -F "file=@$pdf_file" \
        --max-time "$TIMEOUT" \
        -w "\n%{http_code}")

    http_code=$(echo "$response" | tail -1)
    body=$(echo "$response" | head -n -1)

    if [ "$http_code" = "200" ]; then
        # Extract document info from response
        doc_id=$(echo "$body" | grep -o '"id":"[^"]*"' | cut -d'"' -f4)
        chunk_count=$(echo "$body" | grep -o '"chunkCount":[0-9]*' | cut -d':' -f2)
        status=$(echo "$body" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)

        echo "✅ Success! Doc ID: $doc_id | Status: $status | Chunks: $chunk_count"
        ((uploaded++))
    else
        echo "❌ Failed (HTTP $http_code)"
        if [ ! -z "$body" ]; then
            echo "   Error: $(echo "$body" | cut -c1-100)"
        fi
        ((failed++))
    fi

    ((current++))
    echo ""
done

echo "================================"
echo "📊 Upload Summary"
echo "================================"
echo "✅ Uploaded: $uploaded/$pdf_count"
echo "❌ Failed: $failed/$pdf_count"
echo ""

if [ $failed -eq 0 ]; then
    echo "🎉 All files uploaded successfully!"
    exit 0
else
    echo "⚠️  Some files failed. Check the errors above."
    exit 1
fi
