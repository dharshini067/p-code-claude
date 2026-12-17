function ArtifactSelect({
  id,
  artifacts,
  value,
  onChange,
  isLoading,
  errorMessage,
}) {
  return (
    <>
      <label className="form-label" htmlFor={id}>
        Source artifact
      </label>
      <select
        className="text-input"
        disabled={isLoading || artifacts.length === 0}
        id={id}
        onChange={(event) => onChange(event.target.value)}
        required
        value={value}
      >
        <option value="">
          {isLoading ? "Loading artifacts..." : "Select an artifact"}
        </option>
        {artifacts.map((artifact) => (
          <option key={artifact.artifact_name} value={artifact.artifact_name}>
            {artifact.artifact_name}
          </option>
        ))}
      </select>
      {errorMessage && (
        <p className="feedback feedback--error" role="alert">
          {errorMessage}
        </p>
      )}
      {!isLoading && artifacts.length === 0 && !errorMessage && (
        <p className="empty-value">Upload an artifact to continue.</p>
      )}
    </>
  );
}

export default ArtifactSelect;
