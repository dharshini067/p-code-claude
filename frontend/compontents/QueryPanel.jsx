import { useState } from "react";
import ReactMarkdown from "react-markdown";

import api from "../services/api.js";
import ArtifactSelect from "./ArtifactSelect.jsx";

function QueryPanel({ artifacts, isLoadingArtifacts, artifactError }) {
  const [artifactName, setArtifactName] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const submitQuestion = async (event) => {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || !artifactName || isLoading) return;

    setIsLoading(true);
    setErrorMessage("");
    setResult(null);
    try {
      const { data } = await api.post("/query", {
        question: trimmedQuestion,
        artifact_name: artifactName,
      });
      setResult(data);
    } catch (error) {
      setErrorMessage(
        error.response?.data?.detail ||
          "The question could not be answered. Check the API and index.",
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
            ?
          </span>
          <div>
            <h3>Ask your artifacts</h3>
            <p>Get a grounded answer from your indexed files.</p>
          </div>
        </div>
        <span className="panel-tag">RAG QUERY</span>
      </div>

      <form onSubmit={submitQuestion}>
        <ArtifactSelect
          artifacts={artifacts}
          errorMessage={artifactError}
          id="query-artifact"
          isLoading={isLoadingArtifacts}
          onChange={setArtifactName}
          value={artifactName}
        />
        <label className="form-label" htmlFor="artifact-question">
          Your question
        </label>
        <textarea
          className="text-area"
          id="artifact-question"
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="For example: What tables are created, and how are they related?"
          required
          value={question}
        />
        <div className="form-footer">
          <span className="helper-text">
            Answers use retrieved evidence from your artifact index.
          </span>
          <button
            className="primary-button"
            disabled={!question.trim() || !artifactName || isLoading}
            type="submit"
          >
            {isLoading && <span className="button-spinner" aria-hidden="true" />}
            {isLoading ? "Thinking" : "Ask question"}
          </button>
        </div>
      </form>

      {errorMessage && (
        <p className="feedback feedback--error" role="alert">
          {errorMessage}
        </p>
      )}

      {result && (
        <div className="result-panel" aria-live="polite">
          <div className="result-header">
            <strong>Generated answer</strong>
            <span className="panel-tag">
              {result.answer_source ?? "Claude LLM"}
            </span>
          </div>
          <div className="result-content result-content--markdown">
            <ReactMarkdown>{result.answer}</ReactMarkdown>
          </div>
          {result.support_warning && (
            <p className="feedback feedback--warning" role="status">
              {result.support_warning}
            </p>
          )}
          <div className="query-transparency">
            {result.answer_source === "SQL parser" ? (
              <p className="quality-disclaimer">
                The selected SQL file was checked directly for CHECK
                constraints. Vector retrieval was skipped, so candidate counts
                and retrieval or grounding metrics do not apply.
              </p>
            ) : (
              <>
                <div
                  className="quality-metrics"
                  aria-label="Answer quality estimates"
                >
                  <section className="confidence-panel">
                    <div className="confidence-heading">
                      <strong>Retrieval quality</strong>
                      <span>
                        {result.evidence_match_percent == null
                          ? "Unavailable"
                          : `${Math.round(result.evidence_match_percent)}%`}
                      </span>
                    </div>
                    {result.evidence_match_percent != null && (
                      <div className="confidence-track" aria-hidden="true">
                        <span
                          style={{
                            width: `${Math.min(100, Math.max(0, result.evidence_match_percent))}%`,
                          }}
                        />
                      </div>
                    )}
                    <p>Average similarity of chunks used for the answer.</p>
                  </section>

                  <section className="confidence-panel">
                    <div className="confidence-heading">
                      <strong>Claude grounding estimate</strong>
                      <span>
                        {result.grounding_percent == null
                          ? "Unavailable"
                          : `${Math.round(result.grounding_percent)}%`}
                      </span>
                    </div>
                    {result.grounding_percent != null && (
                      <div className="confidence-track" aria-hidden="true">
                        <span
                          style={{
                            width: `${Math.min(100, Math.max(0, result.grounding_percent))}%`,
                          }}
                        />
                      </div>
                    )}
                    <p>
                      {result.grounding_total_claims == null
                        ? "Claude evaluates answer claims against the retrieved evidence."
                        : `${result.grounding_supported_claims} of ${result.grounding_total_claims} claims judged supported by Claude.`}
                    </p>
                  </section>

                  <section className="confidence-panel">
                    <div className="confidence-heading">
                      <strong>Overall answer quality</strong>
                      <span>
                        {result.answer_quality_percent == null
                          ? "Unavailable"
                          : `${Math.round(result.answer_quality_percent)}%`}
                      </span>
                    </div>
                    {result.answer_quality_percent != null && (
                      <div className="confidence-track" aria-hidden="true">
                        <span
                          style={{
                            width: `${Math.min(100, Math.max(0, result.answer_quality_percent))}%`,
                          }}
                        />
                      </div>
                    )}
                    <p>40% retrieval quality + 60% Claude grounding estimate.</p>
                  </section>
                </div>

                <p className="quality-disclaimer">
                  These are estimates, not measured answer accuracy. Claude
                  evaluates its own answer; verify important claims against the
                  source artifacts. Chunks below{" "}
                  {result.minimum_relevance_percent ?? 60}% are excluded; it
                  reranks up to {result.retrieval_top_k ?? 10} candidates and
                  uses at most {result.rerank_top_k ?? 5}.
                </p>

                <section
                  className="evidence-section"
                  aria-label="Retrieved evidence"
                >
                  <div className="evidence-section-heading">
                    <strong>Retrieved candidates</strong>
                    <span>
                      {result.evidence?.length ?? 0} of up to{" "}
                      {result.retrieval_top_k ?? 10}
                    </span>
                  </div>
                  {result.evidence?.length ? (
                    <div className="evidence-list">
                      {result.evidence.map((chunk) => (
                        <article
                          className="evidence-card"
                          key={chunk.chunk_id}
                        >
                          <div className="evidence-card-heading">
                            <strong title={chunk.artifact}>
                              {chunk.artifact}
                            </strong>
                            <span className="evidence-score">
                              {chunk.relevance_score == null
                                ? "Similarity unavailable"
                                : `${Math.round(chunk.relevance_score * 100)}% match`}
                            </span>
                          </div>
                          <pre>{chunk.text}</pre>
                        </article>
                      ))}
                    </div>
                  ) : (
                    <p className="empty-value">
                      No source chunks were retrieved.
                    </p>
                  )}
                </section>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

export default QueryPanel;
