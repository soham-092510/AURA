import { useRef, useState } from "react";
import { AlertCircle, FileText, Loader2, Trash2, Upload } from "lucide-react";
import { api } from "../api";
import type { DocumentRecord } from "../types";

interface DocumentsViewProps {
  documents: DocumentRecord[];
  onRefresh: () => Promise<void>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentsView({ documents, onRefresh }: DocumentsViewProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const doc = await api.uploadDocument(file);
      setNotice(`Indexed "${doc.filename}" (${doc.page_count} page(s), ${doc.chunk_count} chunk(s)).`);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const handleDelete = async (doc: DocumentRecord) => {
    setDeletingId(doc.doc_id);
    setError(null);
    setNotice(null);
    try {
      await api.deleteDocument(doc.doc_id);
      setNotice(`Deleted "${doc.filename}".`);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="aura-heading text-2xl text-[var(--aura-text)]">Evidence Documents</h1>
          <p className="mt-1 text-sm text-[var(--aura-muted)]">
            Upload local <span className="font-mono text-xs">.txt</span>,{" "}
            <span className="font-mono text-xs">.md</span>, or{" "}
            <span className="font-mono text-xs">.pdf</span> files (text-extractable). Stored
            locally in SQLite with page and chunk provenance.
          </p>
        </div>
        <div>
          <input
            ref={inputRef}
            type="file"
            accept=".txt,.md,.markdown,.pdf"
            className="hidden"
            onChange={(e) => void handleUpload(e.target.files?.[0])}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => inputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-lg aura-btn-primary px-3.5 py-2 text-sm disabled:opacity-60"
          >
            {uploading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            Upload Document
          </button>
        </div>
      </header>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-700 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {documents.length === 0 ? (
        <div className="aura-panel border-dashed p-10 text-center">
          <FileText className="mx-auto h-8 w-8 text-[var(--aura-subtle)]" />
          <p className="mt-3 text-sm font-medium text-[var(--aura-text)]">No documents indexed yet</p>
          <p className="mt-1 text-xs text-[var(--aura-subtle)]">
            Upload a TXT, Markdown, or PDF file so AURA can retrieve grounded passages during
            verification.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto aura-panel">
          <table className="w-full min-w-[600px] text-left text-sm">
            <thead className="border-b border-[var(--aura-border)] bg-[var(--aura-well)] text-[11px] uppercase tracking-wider text-[var(--aura-subtle)]">
              <tr>
                <th className="px-4 py-3 font-medium">Filename</th>
                <th className="px-4 py-3 font-medium">ID</th>
                <th className="px-4 py-3 font-medium">Pages</th>
                <th className="px-4 py-3 font-medium">Chunks</th>
                <th className="px-4 py-3 font-medium">Size</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--aura-border)]">
              {documents.map((doc) => (
                <tr key={doc.doc_id} className="hover:bg-[var(--aura-surface-2)]">
                  <td className="px-4 py-3 font-medium text-[var(--aura-text)]">{doc.filename}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[var(--aura-muted)]">{doc.doc_id}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[var(--aura-text-soft)]">{doc.page_count}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[var(--aura-text-soft)]">{doc.chunk_count}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[var(--aura-muted)]">
                    {formatBytes(doc.size_bytes)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      disabled={deletingId === doc.doc_id}
                      onClick={() => void handleDelete(doc)}
                      aria-label={`Delete ${doc.filename}`}
                      className="inline-flex items-center gap-1 rounded-md border border-[var(--aura-border-strong)] px-2.5 py-1 text-xs text-rose-600 dark:text-rose-300 transition-colors hover:border-rose-400/50 hover:bg-rose-500/10 disabled:opacity-50"
                    >
                      {deletingId === doc.doc_id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" />
                      )}
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
