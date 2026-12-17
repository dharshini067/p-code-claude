import { useState } from "react";

import api from "../services/api.js";
import ArtifactSelect from "./ArtifactSelect.jsx";

const groups = [
  { key: "tables", label: "Tables" },
  { key: "views", label: "Views" },
  { key: "indexes", label: "Indexes" },
  { key: "primary_keys", label: "Primary keys" },
  { key: "foreign_keys", label: "Foreign keys" },
  { key: "business_rules", label: "Business rules" },
  { key: "dependencies", label: "Dependencies" },
];

function MetadataPanel({ artifacts, isLoadingArtifacts, artifactError }) {
  const [question, setQuestion] = useState("Extract database metadata");
  const [artifactName, setArtifactName] = useState("");
  const [metadata, setMetadata] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const submitMetadataRequest = async (event) => {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || !artifactName || isLoading) return;

    setIsLoading(true);
    setErrorMessage("");
    setMetadata(null);
    try {
      const { data } = await api.post("/metadata", {
        question: trimmedQuestion,
        artifact_name: artifactName,
      });
      setMetadata(data);
    } catch (error) {
      setErrorMessage(
        error.response?.data?.detail ||
          "Metadata generation failed. Check the API and retrieved index.",
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="panel-card">
      <div className="panel-heading">
        <div className="panel-heading-main">
          <span className="panel-icon" aria-hidden="true">
            #
          </span>
          <div>
            <h3>Extract metadata</h3>
            <p>Identify database structures and business context.</p>
          </div>
        </div>
        <span className="panel-tag">STRUCTURED</span>
      </div>

      <form onSubmit={submitMetadataRequest}>
        <ArtifactSelect
          artifacts={artifacts}
          errorMessage={artifactError}
          id="metadata-artifact"
          isLoading={isLoadingArtifacts}
          onChange={setArtifactName}
          value={artifactName}
        />

        <label className="form-label" htmlFor="metadata-question">
          What should we identify?
        </label>
        <input
          className="text-input"
          id="metadata-question"
          onChange={(event) => setQuestion(event.target.value)}
          value={question}
          required
        />
        <div className="form-footer">
          <span className="helper-text">
            Extract objects, keys, rules, and dependencies from the selected full file.
          </span>
          <button
            className="primary-button"
            disabled={!question.trim() || !artifactName || isLoading}
            type="submit"
          >
            {isLoading && <span className="button-spinner" aria-hidden="true" />}
            {isLoading ? "Extracting" : "Generate metadata"}
          </button>
        </div>
      </form>

      {errorMessage && (
        <p className="feedback feedback--error" role="alert">
          {errorMessage}
        </p>
      )}

      {metadata && (
        <div className="result-panel" aria-live="polite">
          <div className="result-header">
            <strong>Artifact metadata</strong>
          </div>
          <div className="metadata-overview">
            <div className="metadata-identity">
              <span className="metadata-group-title">Artifact</span>
              <strong>{metadata.artifact_name}</strong>
            </div>
            <div className="metadata-identity">
              <span className="metadata-group-title">Type</span>
              <strong>{metadata.artifact_type}</strong>
            </div>
            <div className="metadata-identity">
              <span className="metadata-group-title">Module</span>
              <strong>{metadata.module_name}</strong>
            </div>
            <div className="metadata-purpose">
              <span className="metadata-group-title">Purpose</span>
              <p>{metadata.purpose}</p>
            </div>
          </div>
          <div className="metadata-groups">
            {groups.map((group) => {
              const items = metadata[group.key] ?? [];
              return (
                <div className="metadata-group" key={group.key}>
                  <span className="metadata-group-title">{group.label}</span>
                  {items.length > 0 ? (
                    <div className="metadata-chips">
                      {items.map((item) => (
                        <span className="metadata-chip" key={item}>
                          {item}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="empty-value">No matches found</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}

export default MetadataPanel;
