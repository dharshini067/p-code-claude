import { useCallback, useEffect, useState } from "react";

import DocumentationPanel from "./compontents/DocumentationPanel.jsx";
import MetadataPanel from "./compontents/MetadataPanel.jsx";
import QueryPanel from "./compontents/QueryPanel.jsx";
import UploadPanel from "./compontents/UploadPanel.jsx";
import api from "./services/api.js";

const navigation = [
  { id: "upload", label: "Artifacts", number: "01" },
  { id: "query", label: "Ask your data", number: "02" },
  { id: "metadata", label: "Metadata", number: "03" },
  { id: "documentation", label: "Documents", number: "04" },
];

function App() {
  const [apiStatus, setApiStatus] = useState("checking");
  const [uploadSummary, setUploadSummary] = useState(null);
  const [artifacts, setArtifacts] = useState([]);
  const [isLoadingArtifacts, setIsLoadingArtifacts] = useState(true);
  const [artifactError, setArtifactError] = useState("");

  const loadArtifacts = useCallback(async () => {
    setIsLoadingArtifacts(true);
    setArtifactError("");
    try {
      const response = await api.get("/artifacts");
      const items = Array.isArray(response.data?.artifacts)
        ? response.data.artifacts
        : [];
      setArtifacts(items);
    } catch (error) {
      setArtifacts([]);
      setArtifactError(
        error.response?.data?.detail ||
          "Unable to load artifacts. Check that the backend is running.",
      );
    } finally {
      setIsLoadingArtifacts(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    api
      .get("/")
      .then(() => {
        if (active) setApiStatus("online");
      })
      .catch(() => {
        if (active) setApiStatus("offline");
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    loadArtifacts();
  }, [loadArtifacts]);

  const handleUploaded = useCallback(
    (summary) => {
      setUploadSummary(summary);
      loadArtifacts();
    },
    [loadArtifacts]
  );

  const navigateTo = (id) => {
    document.getElementById(id)?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="Artifact Intelligence home">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-copy">
            <strong>artifact</strong>
            <span>INTELLIGENCE</span>
          </span>
        </a>

        <div className="sidebar-caption">WORKSPACE</div>
        <nav className="sidebar-nav" aria-label="Workspace sections">
          {navigation.map((item) => (
            <button
              className="nav-item"
              key={item.id}
              onClick={() => navigateTo(item.id)}
              type="button"
            >
              <span className="nav-number">{item.number}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="stack-card">
            <span className="stack-indicator" />
            <div>
              <strong>RAG pipeline</strong>
              <span>LlamaIndex · ChromaDB · Claude</span>
            </div>
          </div>
          <div className="sidebar-footnote">PEOPLESOFT ANALYSIS PLATFORM</div>
        </div>
      </aside>

      <main className="main-content" id="top">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>Overview</strong>
          </div>
          <div className={`api-status api-status--${apiStatus}`}>
            <span className="status-dot" />
            {apiStatus === "checking"
              ? "Connecting to API"
              : apiStatus === "online"
                ? "API connected"
                : "API unavailable"}
          </div>
        </header>

        <div className="page-content">
          <section className="page-heading">
            <div>
              <p className="eyebrow">YOUR KNOWLEDGE WORKSPACE</p>
              <h1>Artifact intelligence</h1>
              <p className="page-subtitle">
                Ground answers and business documents in the artifacts your team
                already has.
              </p>
            </div>
            <div className="heading-date">
              <span className="heading-date-dot" />
              Local workspace
            </div>
          </section>

          <section className="welcome-panel">
            <div className="welcome-copy">
              <span className="welcome-label">RETRIEVAL-AUGMENTED ANALYSIS</span>
              <h2>From source files to useful answers.</h2>
              <p>
                Upload artifacts, ask questions across them, and generate
                traceable business analysis from retrieved evidence.
              </p>
              <button
                className="welcome-action"
                onClick={() => navigateTo("upload")}
                type="button"
              >
                Add artifacts <span aria-hidden="true">-&gt;</span>
              </button>
            </div>
            <div className="welcome-visual" aria-hidden="true">
              <div className="visual-orbit visual-orbit--outer" />
              <div className="visual-orbit visual-orbit--inner" />
              <div className="visual-core">
                <span className="visual-core-line visual-core-line--one" />
                <span className="visual-core-line visual-core-line--two" />
                <span className="visual-core-line visual-core-line--three" />
              </div>
              <span className="visual-node visual-node--one" />
              <span className="visual-node visual-node--two" />
              <span className="visual-node visual-node--three" />
            </div>
          </section>

          <section className="metrics-row" aria-label="Workspace overview">
            <div className="metric-card">
              <span className="metric-label">LATEST UPLOAD</span>
              <strong>{uploadSummary?.uploaded?.length ?? "—"}</strong>
              <span className="metric-detail">
                {uploadSummary
                  ? `${uploadSummary.uploaded.length === 1 ? "artifact" : "artifacts"} added this session`
                  : "Artifacts added this session"}
              </span>
            </div>
            <div className="metric-card">
              <span className="metric-label">INDEXED CHUNKS</span>
              <strong>{uploadSummary?.chunks ?? "—"}</strong>
              <span className="metric-detail">Available for retrieval</span>
            </div>
            <div className="metric-card metric-card--accent">
              <span className="metric-label">ANALYSIS TOOLS</span>
              <strong>04</strong>
              <span className="metric-detail">
                Upload, query, metadata, documents
              </span>
            </div>
          </section>

          <div className="section-heading">
            <div>
              <p className="eyebrow">GET STARTED</p>
              <h2>Workspace tools</h2>
            </div>
            <span className="section-hint">Your files stay in local storage</span>
          </div>

          <div className="workspace-grid">
            <div className="panel-span-two" id="upload">
              <UploadPanel
                artifacts={artifacts}
                onUploaded={handleUploaded}
              />
            </div>
            <div className="panel-span-two" id="query">
              <QueryPanel
                artifacts={artifacts}
                artifactError={artifactError}
                isLoadingArtifacts={isLoadingArtifacts}
              />
            </div>
            <div id="metadata">
              <MetadataPanel
                artifacts={artifacts}
                artifactError={artifactError}
                isLoadingArtifacts={isLoadingArtifacts}
              />
            </div>
            <div id="documentation">
              <DocumentationPanel
                artifacts={artifacts}
                artifactError={artifactError}
                isLoadingArtifacts={isLoadingArtifacts}
              />
            </div>
          </div>

          <footer className="page-footer">
            <span>Artifact Intelligence</span>
            <span>Built for evidence-grounded analysis</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;