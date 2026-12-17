import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import api from "../services/api.js";
import ArtifactSelect from "./ArtifactSelect.jsx";

const documentTypes = [
  { value: "BRD", label: "Business Requirements (BRD)" },
  { value: "FRD", label: "Functional Requirements (FRD)" },
  { value: "PTM", label: "Traceability Matrix (PTM)" },
  { value: "Technical Specification", label: "Technical Specification" },
];

function DocumentationPanel({ artifacts, isLoadingArtifacts, artifactError }) {
  const [artifactName, setArtifactName] = useState("");
  const [documentType, setDocumentType] = useState("BRD");
  const [documentText, setDocumentText] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const generateDocument = async (event) => {
    event.preventDefault();
    if (!artifactName || isLoading) return;

    setIsLoading(true);
    setErrorMessage("");
    setDocumentText("");
    try {
      const { data } = await api.post("/documentation", {
        document_type: documentType,
        artifact_name: artifactName,
      });
      setDocumentText(typeof data === "string" ? data : JSON.stringify(data, null, 2));
    } catch (error) {
      setErrorMessage(
        error.response?.data?.detail ||
          "Document generation failed. Check the API and retrieved index.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  const downloadDocument = () => {
    const blob = new Blob([documentText], {
      type: "text/plain;charset=utf-8",
    });
    const downloadUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = `${documentType.toLowerCase().replaceAll(" ", "-")}.md`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 0);
  };

  return (
    <section className="panel-card">
      <div className="panel-heading">
        <div className="panel-heading-main">
          <span className="panel-icon" aria-hidden="true">
            D
          </span>
          <div>
            <h3>Generate a document</h3>
            <p>Create an evidence-grounded business deliverable.</p>
          </div>
        </div>
        <span className="panel-tag">CLAUDE</span>
      </div>

      <form onSubmit={generateDocument}>
        <ArtifactSelect
          artifacts={artifacts}
          errorMessage={artifactError}
          id="documentation-artifact"
          isLoading={isLoadingArtifacts}
          onChange={setArtifactName}
          value={artifactName}
        />
        <label className="form-label" htmlFor="document-type">
          Document type
        </label>
        <select
          className="select-input"
          id="document-type"
          onChange={(event) => setDocumentType(event.target.value)}
          value={documentType}
        >
          {documentTypes.map((type) => (
            <option key={type.value} value={type.value}>
              {type.label}
            </option>
          ))}
        </select>
        <div className="form-footer">
          <span className="helper-text">Generated from retrieved context</span>
          <button
            className="primary-button"
            disabled={!artifactName || isLoading}
            type="submit"
          >
            {isLoading && <span className="button-spinner" aria-hidden="true" />}
            {isLoading ? "Generating" : "Generate document"}
          </button>
        </div>
      </form>

      {errorMessage && (
        <p className="feedback feedback--error" role="alert">
          {errorMessage}
        </p>
      )}

      {documentText && (
        <div className="result-panel" aria-live="polite">
          <div className="result-header">
            <strong>{documentType}</strong>
            <button
              className="secondary-button"
              onClick={downloadDocument}
              type="button"
            >
              Download
            </button>
          </div>
          <div className="result-content result-content--document result-content--markdown">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {documentText}
            </ReactMarkdown>
          </div>
        </div>
      )}
    </section>
  );
}

export default DocumentationPanel;
