import { useState, useEffect, useRef } from "react";
import "./App.css";

const API = "http://localhost:8000";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [dragging, setDragging] = useState(false);
  const [activeSource, setActiveSource] = useState(null);

  const fileInputRef = useRef(null);
  const sourceRefs = useRef({});

  const fetchDocuments = async () => {
    try {
      const res = await fetch(`${API}/documents`);
      if (res.ok) {
        const data = await res.json();
        setDocuments(Array.isArray(data) ? data : data.documents || []);
      }
    } catch (err) {
      console.error("Failed to fetch documents:", err);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    setUploadMsg("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API}/upload`, { method: "POST", body: formData });
      if (!res.ok) throw new Error("Upload failed");
      setUploadMsg(`Indexed "${file.name}"`);
      fetchDocuments();
    } catch {
      setUploadMsg("Upload failed. Check backend.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (docId) => {
    try {
      await fetch(`${API}/documents/${docId}`, { method: "DELETE" });
      fetchDocuments();
    } catch (err) {
      console.error("Delete failed:", err);
    }
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!question.trim() || loading) return;
    setLoading(true);
    setAnswer("");
    setSources([]);
    setActiveSource(null);
    try {
      const res = await fetch(`${API}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      setAnswer(data.answer || "No answer returned.");
      setSources(data.sources || []);
    } catch {
      setAnswer("Error connecting to backend. Make sure FastAPI is running on port 8000.");
    } finally {
      setLoading(false);
    }
  };

  const scrollToSource = (num) => {
    const idx = num - 1;
    setActiveSource(idx);
    sourceRefs.current[idx]?.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => setActiveSource(null), 2200);
  };

  const renderAnswerWithCitations = (text) => {
    const parts = text.split(/(\[Source\s+\d+\])/gi);
    return parts.map((part, i) => {
      const match = part.match(/\[Source\s+(\d+)\]/i);
      if (match) {
        const num = parseInt(match[1], 10);
        return (
          <button
            key={i}
            type="button"
            className="cite-badge"
            onClick={() => scrollToSource(num)}
            title={`Jump to Source ${num}`}
          >
            [{num}]
          </button>
        );
      }
      return <span key={i}>{part}</span>;
    });
  };

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div>
          <div className="brand">
            <span className="brand-dot" />
            <span>Hybrid RAG Engine</span>
          </div>
          <p className="brand-sub">Citation-Verified Knowledge Base</p>
        </div>

        {/* Drag & Drop Upload */}
        <div
          className={`dropzone ${dragging ? "dragging" : ""}`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            handleUpload(e.dataTransfer.files[0]);
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf"
            hidden
            onChange={(e) => handleUpload(e.target.files[0])}
          />
          <div className="dropzone-title">
            {uploading ? "Indexing PDF..." : "Drop PDF here or click to upload"}
          </div>
          <div className="dropzone-hint">Hybrid vector + keyword indexing</div>
          {uploadMsg && <div className="upload-status">{uploadMsg}</div>}
        </div>

        {/* Indexed Documents */}
        <div>
          <div className="section-label">Indexed Documents ({documents.length})</div>
          <div className="doc-list" style={{ marginTop: "0.6rem" }}>
            {documents.length === 0 ? (
              <p className="brand-sub">No documents uploaded yet.</p>
            ) : (
              documents.map((doc) => {
                const id = doc.id ?? doc.doc_id;
                const name = doc.filename ?? doc.name ?? `Document ${id}`;
                return (
                  <div key={id} className="doc-card">
                    <span className="doc-name" title={name}>{name}</span>
                    <button
                      className="delete-btn"
                      onClick={() => handleDelete(id)}
                      title="Delete document"
                    >
                      ✕
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-panel">
        <header className="topbar">
          <strong>Ask your documents</strong>
          <span className="status-pill">● PostgreSQL + pgvector</span>
        </header>

        <div className="content-scroll">
          {!answer && !loading && (
            <div className="empty-state">
              <h2>Citation-Verified Search</h2>
              <p>Upload a PDF in the sidebar and ask a question below. Click any citation badge to highlight the exact source chunk.</p>
            </div>
          )}

          {loading && (
            <div className="answer-card">
              <div className="answer-label">Searching & Generating</div>
              <span className="loading-pulse">Running hybrid search and verifying citations...</span>
            </div>
          )}

          {answer && !loading && (
            <div className="answer-card">
              <div className="answer-label">Answer</div>
              <div className="answer-text">{renderAnswerWithCitations(answer)}</div>
            </div>
          )}

          {sources.length > 0 && (
            <div className="sources-grid">
              <div className="section-label">Verified Sources ({sources.length})</div>
              {sources.map((src, idx) => (
                <div
                  key={idx}
                  ref={(el) => (sourceRefs.current[idx] = el)}
                  className={`source-card ${activeSource === idx ? "highlighted" : ""}`}
                >
                  <div className="source-header">
                    <span>Source {idx + 1}</span>
                    <span>{src.filename || src.document_name || ""}</span>
                  </div>
                  <div className="source-body">
                    {src.content || src.text || ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="query-bar">
          <form className="query-form" onSubmit={handleAsk}>
            <input
              type="text"
              className="query-input"
              placeholder="Ask a question about your uploaded documents..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button type="submit" className="ask-btn" disabled={loading}>
              {loading ? "Thinking..." : "Ask"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}