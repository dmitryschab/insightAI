import React, { useState } from 'react';
import './AgentChat.css';
import { ChatMessage, AgentChatResponse, Document } from '../types';
import { agentService } from '../services/agentService';
import { documentService } from '../services/documentService';
import PDFViewer from './PDFViewer';

const AgentChat: React.FC = () => {
  const [message, setMessage] = useState('');
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedAgent, setSelectedAgent] = useState<'langchain' | 'semantic-kernel'>(() => {
    try {
      const saved = localStorage.getItem('agent_selected_framework');
      if (saved === 'semantic-kernel' || saved === 'langchain') return saved;
    } catch {}
    return 'langchain';
  });
  const [pdfViewerOpen, setPdfViewerOpen] = useState(false);
  const [currentPDF, setCurrentPDF] = useState<{
    documentId: string;
    filename: string;
    pageNumber?: number;
  } | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);

  // Keys for per-agent persisted history
  const historyKey = React.useMemo(() => `agent_chat_history_${selectedAgent}`, [selectedAgent]);

  // Load documents on mount
  React.useEffect(() => {
    const loadDocs = async () => {
      try {
        const docs = await documentService.getDocuments();
        setDocuments(docs);
      } catch (err) {
        console.error('Failed to load documents', err);
      }
    };
    loadDocs();
  }, []);

  // Load chat history for current agent on mount and when switching agents
  React.useEffect(() => {
    try {
      const raw = localStorage.getItem(historyKey);
      if (raw) {
        const parsed: ChatMessage[] = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          setChatHistory(parsed);
        }
      } else {
        setChatHistory([]);
      }
    } catch {
      // ignore parse errors; start fresh
      setChatHistory([]);
    }
  }, [historyKey]);

  // Persist chat history when it changes
  React.useEffect(() => {
    try {
      localStorage.setItem(historyKey, JSON.stringify(chatHistory));
    } catch {}
  }, [chatHistory, historyKey]);

  // Persist selected agent
  React.useEffect(() => {
    try { localStorage.setItem('agent_selected_framework', selectedAgent); } catch {}
  }, [selectedAgent]);

  // Handle citation click
  const handleCitationClick = (filename: string, chunkNum: string, pageNum?: string, docId?: string) => {
    console.log('Citation clicked:', { filename, chunkNum, pageNum, docId });
    console.log('Available documents:', documents.map(d => ({ id: d.id, fileName: d.fileName })));

    let doc = null;
    let matchStrategy = '';

    // Strategy 1: Try to find document by ID first (most reliable)
    if (docId) {
      doc = documents.find((d) => d.id === docId);
      if (doc) {
        matchStrategy = 'document ID';
        console.log('✓ Document matched by ID:', docId);
      } else {
        console.warn('⚠️ Document ID in citation not found:', docId);
      }
    }

    // Strategy 2: Try exact filename match (case-sensitive)
    if (!doc && filename && filename !== 'Unknown') {
      doc = documents.find((d) => d.fileName === filename);
      if (doc) {
        matchStrategy = 'exact filename match';
        console.log('✓ Document matched by exact filename:', filename);
      }
    }

    // Strategy 3: Try case-insensitive match
    if (!doc && filename && filename !== 'Unknown') {
      doc = documents.find((d) => d.fileName.toLowerCase() === filename.toLowerCase());
      if (doc) {
        matchStrategy = 'case-insensitive filename match';
        console.warn('⚠️ Document matched by case-insensitive filename:', filename);
      }
    }

    // Strategy 4: Try partial match (more lenient, use with caution)
    if (!doc && filename && filename !== 'Unknown') {
      // Only match if the filename appears to be a substring in a reasonable way
      const nameWithoutExt = filename.split('.')[0].toLowerCase();
      doc = documents.find((d) => {
        const docNameWithoutExt = d.fileName.split('.')[0].toLowerCase();
        return docNameWithoutExt === nameWithoutExt ||
               (d.fileName.toLowerCase().includes(filename.toLowerCase()) && filename.length > 3);
      });
      if (doc) {
        matchStrategy = 'partial filename match';
        console.warn('⚠️ Document matched by partial filename (fallback):', filename);
      }
    }

    if (doc) {
      console.log(`✓ Document found via ${matchStrategy}:`, doc);
      setCurrentPDF({
        documentId: doc.id,
        filename: doc.fileName,
        pageNumber: pageNum ? parseInt(pageNum) : undefined,
      });
      setPdfViewerOpen(true);
    } else {
      console.error('✗ Document not found. Citation references:', { filename, docId, availableDocs: documents.length });
      alert(`Document "${filename}" not found. It may have been deleted.\n\nTip: Make sure the document is uploaded and processed. Check browser console for debugging details.`);
    }
  };

  // Format message to highlight citations and make them clickable
  const formatMessageWithCitations = (text: string): string => {
    // Normalize common agent citation wrappers to a canonical form
    // e.g. "[USE THIS CITATION: [Source: ..., Chunk X, Page Y, DocID: ...]]" -> "[Source: ..., Chunk X, Page Y, DocID: ...]"
    const normalized = text
      .replace(/\[USE THIS CITATION:\s*(\[[^\]]+\])\]/gi, '$1')
      .replace(/\(USE THIS CITATION:\s*(\[[^\]]+\])\)/gi, '$1');
    // Store citations temporarily with placeholders to avoid HTML escaping issues
    const citations: string[] = [];
    let citationIndex = 0;

    // First pass: Find citations and replace with placeholders
    const withPlaceholders = normalized.replace(
      /\[([^\]]+)\]/g,
      (match: string, content: string) => {
        // Check if this looks like a citation (contains "Source:")
        if (!/source\s*:/i.test(content)) {
          return match; // Not a citation, leave as-is for HTML escaping
        }

        // Split by semicolon ONLY when followed by "Source:" to avoid breaking &amp;
        const sources = content.split(/;\s*(?=Source:)/).map((s: string) => s.trim());

        const formattedSources = sources.map((source: string) => {
          // Match: Source: filename, Chunk X, Page Y, DocID: uuid
          const citationMatch = source.match(
            /Source:\s*([^,]+),\s*Chunk\s*(\d+)(?:,\s*Page\s*(\d+))?(?:,\s*Doc\s*ID\s*:\s*([^,]+))?/i
          );

          if (citationMatch) {
            const [, filename, chunkNum, pageNum, docId] = citationMatch;
            const cleanFilename = filename.trim();
            const cleanDocId = docId?.trim() || '';

            const encodedData = encodeURIComponent(
              JSON.stringify({ filename: cleanFilename, chunkNum, pageNum, docId: cleanDocId })
            );

            // Escape special characters for onclick attribute
            const escapedFilename = cleanFilename.replace(/'/g, "\\'").replace(/"/g, '&quot;');
            const escapedDocId = cleanDocId.replace(/'/g, "\\'").replace(/"/g, '&quot;');

            return `<span class=\"citation\" data-citation=\"${encodedData}\" onclick=\"window.handleCitationClick('${escapedFilename}', '${chunkNum}', '${pageNum || ''}', '${escapedDocId}')\" title=\"Click to view in PDF\">Source: ${cleanFilename}, Chunk ${chunkNum}${pageNum ? `, Page ${pageNum}` : ''}</span>`;
          }

          // If no match, return source as-is
          return source;
        }).join('; ');

        // Store formatted citation and return placeholder
        const placeholder = `___CITATION_${citationIndex}___`;
        citations[citationIndex] = `[${formattedSources}]`;
        citationIndex++;
        return placeholder;
      }
    );

    // Second pass: Escape HTML in the remaining text
    const escaped = withPlaceholders
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');

    // Third pass: Restore citations (they're already formatted as HTML)
    let result = escaped;
    citations.forEach((citation, index) => {
      result = result.replace(`___CITATION_${index}___`, citation);
    });

    // Preserve line breaks
    result = result.replace(/\n/g, '<br/>');

    // Final pass: also convert any bare "Source: ..." that were not bracketed into clickable spans
    // This is best-effort and matches minimal pattern "Source: filename, Chunk N(, Page P)?(, DocID: X)?"
    result = result.replace(/(Source:\s*[^,<><]*?,\s*Chunk\s*\d+(?:,\s*Page\s*\d+)?(?:,\s*Doc\s*ID\s*:\s*[^,<><]+)?)/gi, (m: string) => {
      const citationMatch = m.match(/Source:\s*([^,]+),\s*Chunk\s*(\d+)(?:,\s*Page\s*(\d+))?(?:,\s*Doc\s*ID\s*:\s*([^,]+))?/i);
      if (!citationMatch) return m;
      const [, filename, chunkNum, pageNum, docId] = citationMatch;
      const cleanFilename = filename.trim();
      const cleanDocId = (docId || '').trim();
      const encodedData = encodeURIComponent(
        JSON.stringify({ filename: cleanFilename, chunkNum, pageNum, docId: cleanDocId })
      );
      const escapedFilename = cleanFilename.replace(/'/g, "\\'").replace(/\"/g, '&quot;');
      const escapedDocId = cleanDocId.replace(/'/g, "\\'").replace(/\"/g, '&quot;');
      return `<span class=\"citation\" data-citation=\"${encodedData}\" onclick=\"window.handleCitationClick('${escapedFilename}', '${chunkNum}', '${pageNum || ''}', '${escapedDocId}')\" title=\"Click to view in PDF\">${m}</span>`;
    });

    return result;
  };

  // Make citation click handler globally accessible
  React.useEffect(() => {
    (window as any).handleCitationClick = handleCitationClick;
    return () => {
      delete (window as any).handleCitationClick;
    };
  }, [documents]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!message.trim()) {
      alert('Please enter a message');
      return;
    }

    try {
      setLoading(true);

      // Add user message to history
      const userMessage: ChatMessage = { role: 'user', content: message };
      const updatedHistory = [...chatHistory, userMessage];
      setChatHistory(updatedHistory);

      // Clear input
      setMessage('');

      // Call appropriate agent
      let response: AgentChatResponse;
      if (selectedAgent === 'langchain') {
        response = await agentService.chatWithLangChain({
          message: userMessage.content,
          conversationHistory: chatHistory,
        });
      } else {
        response = await agentService.chatWithSemanticKernel({
          message: userMessage.content,
          conversationHistory: chatHistory,
        });
      }

      // Add assistant response to history
      const assistantMessage: ChatMessage = {
        role: 'assistant',
        content: response.answer,
      };
      setChatHistory([...updatedHistory, assistantMessage]);

      // Display limit warning if present
      if ((response as any).limitWarning) {
        console.warn('Agent limit warning:', (response as any).limitWarning);
        // eslint-disable-next-line no-alert
        alert('Note: The agent hit its step/time limits. Try a narrower question or ask to search all documents.');
      }

      // Display citation warning if present
      if ((response as any).citationWarning) {
        console.warn('Citation warning:', (response as any).citationWarning);
        // eslint-disable-next-line no-alert
        alert((response as any).citationWarning);
      }
    } catch (error) {
      console.error('Agent chat error:', error);
      alert('Failed to get response from agent.');
    } finally {
      setLoading(false);
    }
  };

  const clearHistory = () => {
    setChatHistory([]);
    try { localStorage.removeItem(historyKey); } catch {}
  };

  return (
    <div className="agent-chat">
      <div className="agent-header">
        <h2>🤖 AI Agent Chat</h2>
        <div className="agent-selector">
          <label>Framework:</label>
          <select
            value={selectedAgent}
            onChange={(e) =>
              setSelectedAgent(e.target.value as 'langchain' | 'semantic-kernel')
            }
          >
            <option value="langchain">LangChain (Python)</option>
            <option value="semantic-kernel">Semantic Kernel (.NET)</option>
          </select>
          <button onClick={clearHistory} className="clear-button">
            Clear History
          </button>
        </div>
      </div>

      <div className="chat-messages">
        {chatHistory.length === 0 ? (
          <div className="empty-state">
            <p>👋 Start a conversation with the AI agent!</p>
            <p className="hint">
              Try asking:
              <br />
              • "What documents do I have?"
              <br />
              • "Search for information about [topic]"
              <br />
              • "Give me statistics about my documents"
              <br />• "What's in the Q4 report?"
            </p>
          </div>
        ) : (
          chatHistory.map((msg, index) => (
            <div
              key={index}
              className={`message ${msg.role === 'user' ? 'user-message' : 'assistant-message'}`}
            >
              <div className="message-role">
                {msg.role === 'user' ? '👤 You' : '🤖 Agent'}
              </div>
              <div
                className="message-content"
                dangerouslySetInnerHTML={{
                  __html: formatMessageWithCitations(msg.content)
                }}
              />
            </div>
          ))
        )}
        {loading && (
          <div className="message assistant-message">
            <div className="message-role">🤖 Agent</div>
            <div className="message-content typing">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSend} className="chat-input-form">
        <textarea
          className="chat-input"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Ask the agent anything about your documents..."
          rows={3}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              handleSend(e);
            }
          }}
        />
        <button type="submit" className="send-button" disabled={loading}>
          {loading ? 'Thinking...' : '💬 Send'}
        </button>
      </form>

      <div className="agent-info">
        <strong>Agent Type:</strong>{' '}
        {selectedAgent === 'langchain' ? 'ReAct Agent (LangChain)' : 'Planner Agent (Semantic Kernel)'}
        <br />
        <strong>Tools:</strong> Document Search, List Documents, Get Stats, Get Time
      </div>

      {pdfViewerOpen && currentPDF && (
        <PDFViewer
          documentId={currentPDF.documentId}
          filename={currentPDF.filename}
          pageNumber={currentPDF.pageNumber}
          onClose={() => setPdfViewerOpen(false)}
        />
      )}
    </div>
  );
};

export default AgentChat;
