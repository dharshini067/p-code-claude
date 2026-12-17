import { useRef, useState } from "react";

import api from "../services/api.js";

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getErrorMessage(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  return "Upload failed. Check that the backend is running and try again.";
}

function UploadPanel({ onUploaded }) {
  const [files, setFiles] = useState([]);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const inputRef = useRef(null);

  const submitUpload = async (event) => {
    event.preventDefault();
    if (files.length === 0 || isUploading) return;

    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));

    setIsUploading(true);
    setFeedback(null);
    try {
      const { data } = await api.post("/upload", formData);
      setFeedback({
        type: "success",
        message: `Uploaded ${data.uploaded.length} artifact${data.uploaded.length === 1 ? "" : "s"} and indexed ${data.chunks} chunks.`,
      });
      onUploaded?.(data);
      setFiles([]);
      if (inputRef.current) inputRef.current.value = "";
    } catch (error) {
      setFeedback({ type: "error", message: getErrorMessage(error) });
    } finally {
      setIsUploading(false);
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    const droppedFiles = Array.from(event.dataTransfer.files);
    if (droppedFiles.length) {
      setFiles((current) => [...current, ...droppedFiles]);
      setFeedback(null);
    }
  };

  return (
    <section className="panel-card">
      <div className="panel-heading">
        <div className="panel-heading-main">
          <span className="panel-icon" aria-hidden="true">
            +
          </span>
          <div>
            <h3>Upload artifacts</h3>
            <p>Add one or more files to your searchable repository.</p>
          </div>
        </div>
        <span className="panel-tag">MULTI-FILE</span>
      </div>

      <form onSubmit={submitUpload}>
        <label
          className={`drop-zone${isDragging ? " drop-zone--active" : ""}`}
          htmlFor="artifact-files"
          onDragEnter={(event) => {
            event.preventDefault();
            setIsDragging(true);
          }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            className="visually-hidden"
            id="artifact-files"
            multiple
            onChange={(event) => {
              setFiles(Array.from(event.target.files ?? []));
              setFeedback(null);
            }}
            type="file"
          />
          <span className="drop-zone-mark" aria-hidden="true">
            ↑
          </span>
          <strong>Drop files here or browse</strong>
          <span>Select multiple artifacts to upload and index together</span>
        </label>

        {files.length > 0 && (
          <ul className="file-list" aria-label="Selected files">
            {files.map((file, index) => (
              <li
                className="file-item"
                key={`${file.name}-${file.lastModified}-${index}`}
              >
                <span className="file-item-name">{file.name}</span>
                <span className="file-item-size">{formatSize(file.size)}</span>
              </li>
            ))}
          </ul>
        )}

        <div className="panel-actions">
          <button
            className="primary-button"
            disabled={files.length === 0 || isUploading}
            type="submit"
          >
            {isUploading && <span className="button-spinner" aria-hidden="true" />}
            {isUploading
              ? "Uploading and indexing"
              : files.length
                ? `Upload ${files.length} artifact${files.length === 1 ? "" : "s"}`
                : "Upload artifacts"}
          </button>
          {files.length > 0 && !isUploading && (
            <button
              className="secondary-button"
              onClick={() => {
                setFiles([]);
                setFeedback(null);
                if (inputRef.current) inputRef.current.value = "";
              }}
              type="button"
            >
              Clear selection
            </button>
          )}
        </div>
      </form>

      {feedback && (
        <p
          className={`feedback${feedback.type === "error" ? " feedback--error" : ""}`}
          role={feedback.type === "error" ? "alert" : "status"}
        >
          {feedback.message}
        </p>
      )}
    </section>
  );
}

export default UploadPanel;
