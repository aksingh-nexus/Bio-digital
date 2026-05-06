import { useEffect, useRef, useState } from "react";

const statusLabels = {
  idle: "Loading models...",
  loading: "Loading BioDigital viewer...",
  ready: "Viewer ready",
  error: "Unable to load viewer"
};

const HUMAN_API_SRC = "https://developer.biodigital.com/builds/api/human-api-3.0.0.min.js";
const WIDGET_ID = "myWidget";
const GREEN_HIGHLIGHT = [0.12, 0.76, 0.22];



function sendBestEffort(human, message, payload) {
  try {
    human.send(message, payload);
  } catch (error) {
    console.warn(`BioDigital message failed: ${message}`, { payload, error });
  }
}

function configureViewerUi(human) {
  sendBestEffort(human, "ui.setDisplay", {
    help: false,
    nav: false,
    fullscreen: false,
    info: false,
    tools: false,
    annotations: false,
    objectTree: false,
    anatomyLabels: false,
    whiteboard: false,
    share: false,
    tour: false,
    playPause: false,
    scrubber: false,
    audio: false
  });
  sendBestEffort(human, "labels.setEnabled", { enable: false });
  sendBestEffort(human, "tooltips.setEnabled", { enable: false });
  sendBestEffort(human, "annotations.setShown", { shown: false });
  
  // Disable default highlight-on-hover effect
  sendBestEffort(human, "scene.disableHighlightOnHover");
  sendBestEffort(human, "scene.enableHighlightOnHover", false);

  // Completely disable picking
  sendBestEffort(human, "scene.pickingMode", "none");
  sendBestEffort(human, "scene.disablePicking");
}

function setHighlightColor(human, color = GREEN_HIGHLIGHT) {
  sendBestEffort(human, "scene.setHighlightColor", {
    tintColor: color,
    brightness: 0.25,
    contrast: 0.5
  });
}

function sendLockedSelection(human, objectIds) {
  const selectionPayload = { replace: true };
  objectIds.forEach((objectId) => {
    selectionPayload[objectId] = true;
  });
  sendBestEffort(human, "scene.selectObjects", selectionPayload);
}

function App() {
  const [models, setModels] = useState([]);
  const [selectedModelId, setSelectedModelId] = useState("");
  const [developerKey, setDeveloperKey] = useState("");
  const [status, setStatus] = useState("idle");
  const [errorMessage, setErrorMessage] = useState("");
  const [highlightStatus, setHighlightStatus] = useState("");
  const iframeRef = useRef(null);
  const humanRef = useRef(null);
  const highlightedObjectIdsRef = useRef([]);
  const selectedModel = models.find((model) => model.id === selectedModelId);
  const selectedHighlight = selectedModel?.highlights?.[0] || null;
  const viewerUrl =
    selectedModel && developerKey
      ? selectedModel.content_api_match?.bookmark_id
        ? `https://human.biodigital.com/widget/?be=${encodeURIComponent(selectedModel.content_api_match.bookmark_id)}&dk=${encodeURIComponent(developerKey)}&ui-menu=false&ui-panel=false&ui-info=false&ui-hover=false&bg=11,20,33&ui-dark=true`
        : selectedModel.widget_path
          ? `https://human.biodigital.com/widget/?m=${encodeURIComponent(selectedModel.widget_path)}&dk=${encodeURIComponent(developerKey)}&ui-hover=false&bg=11,20,33&ui-dark=true`
          : `https://human.biodigital.com/widget/?id=${encodeURIComponent(selectedModel.id)}&dk=${encodeURIComponent(developerKey)}&ui-menu=false&ui-panel=false&ui-info=false&ui-hover=false&bg=11,20,33&ui-dark=true`
      : "";

  useEffect(() => {
    let active = true;

    async function loadModels() {
      try {
        const response = await fetch("/api/models");
        if (!response.ok) {
          throw new Error("Failed to load models");
        }

        const data = await response.json();
        console.log("BioDigital /api/models response", data);
        if (!active) {
          return;
        }

        setModels(data.models);
        if (data.models.length > 0) {
          const defaultModel =
            data.models.find((model) => model.name.toLowerCase().includes("anatomy") || model.name.toLowerCase().includes("human")) || data.models[0];
          setSelectedModelId(defaultModel.id);
        }
      } catch (error) {
        if (!active) {
          return;
        }

        setStatus("error");
        setErrorMessage(error.message);
      }
    }

    loadModels();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedModelId) {
      return;
    }

    let active = true;

    async function loadViewerConfig() {
      setStatus("loading");
      setErrorMessage("");

      try {
        const response = await fetch("/api/viewer-config");
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || "Failed to fetch viewer configuration");
        }

        if (!active) {
          return;
        }

        setDeveloperKey(data.developer_key);
        setStatus("ready");
      } catch (error) {
        if (!active) {
          return;
        }

        setStatus("error");
        setErrorMessage(error.message);
      }
    }

    loadViewerConfig();

    return () => {
      active = false;
    };
  }, [selectedModelId]);

  useEffect(() => {
    setHighlightStatus("");
    highlightedObjectIdsRef.current = [];
  }, [selectedModelId]);

  useEffect(() => {
    let active = true;

    if (window.HumanAPI) {
      return undefined;
    }

    const existingScript = document.querySelector(`script[src="${HUMAN_API_SRC}"]`);
    if (existingScript) {
      return undefined;
    }

    const script = document.createElement("script");
    script.src = HUMAN_API_SRC;
    script.async = true;
    script.onerror = () => {
      if (!active) {
        return;
      }

      setStatus("error");
      setErrorMessage("Failed to load the BioDigital viewer API.");
    };

    document.body.appendChild(script);

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!viewerUrl || !iframeRef.current || typeof window.HumanAPI !== "function") {
      return;
    }

    const human = humanRef.current || new window.HumanAPI(WIDGET_ID);
    humanRef.current = human;
    let isActive = true;
    let hasUserInteracted = false;
    let initialHighlightApplied = false;

    const reapplySelection = () => {
      if (!isActive || !highlightedObjectIdsRef.current.length) {
        return;
      }

      setHighlightColor(human, selectedHighlight?.color?.tint || GREEN_HIGHLIGHT);
      sendLockedSelection(human, highlightedObjectIdsRef.current);
    };

    const applyConfiguredHighlight = async () => {
      try {
        if (typeof human.send !== "function" || hasUserInteracted) {
          return;
        }

        configureViewerUi(human);

        if (!selectedHighlight || !selectedHighlight.object_ids || !selectedHighlight.object_ids.length) {
          setHighlightStatus("");
          return;
        }
        
        // Dynamically find Cerebellum and Biceps objects
        human.send("scene.info", (data) => {
          let dynamicTargets = [];
          const checkName = (name, id) => {
             const lower = (name || id || "").toLowerCase();
             return lower.includes('cerebellum') || lower.includes('biceps');
          };

          const traverse = (node) => {
             if (!node) return;
             if (node.objectId && checkName(node.name, node.objectId)) {
                dynamicTargets.push(node.objectId);
             }
             if (node.children) {
                if (Array.isArray(node.children)) {
                   node.children.forEach(traverse);
                } else {
                   Object.values(node.children).forEach(traverse);
                }
             }
          };

          if (data && data.objectId) {
             traverse(data);
          } else if (data) {
             for (let id in data) {
                if (data[id] && checkName(data[id].name, id)) {
                   dynamicTargets.push(id);
                }
             }
          }

          const targetsToSelect = dynamicTargets.length > 0 ? dynamicTargets : selectedHighlight.object_ids;

          // Paint objects using scene.color permanently
          const colorPayload = {};
          const hexColor = typeof selectedHighlight.color === "string" ? selectedHighlight.color : "#1eff38";
          targetsToSelect.forEach(id => {
             colorPayload[id] = hexColor;
          });
          sendBestEffort(human, "scene.color", colorPayload);
          
          // Clear any selection that might be active
          sendBestEffort(human, "scene.selectObjects", { replace: true });

          const primaryObjectId = targetsToSelect[0];
          if (primaryObjectId) {
            sendBestEffort(human, "camera.set", { objectId: primaryObjectId, animate: true });
          }

          if (isActive) {
            setHighlightStatus(dynamicTargets.length > 0 ? `Painted ${dynamicTargets.length} parts green.` : `${selectedHighlight.label} painted.`);
          }
        });

      } catch (error) {
        console.error("BioDigital viewer initialization failed", error);
        if (isActive) {
          setHighlightStatus("Unable to apply the configured highlight.");
        }
      }
    };

    const runHighlightSequence = () => {
      void applyConfiguredHighlight();
      [400, 1200, 2500, 4000].forEach((delay) => {
        window.setTimeout(() => {
          void applyConfiguredHighlight();
        }, delay);
      });
    };

    const frame = iframeRef.current;
    frame.addEventListener("load", runHighlightSequence);

    const readyHandle = human.on?.("human.ready", () => {
      runHighlightSequence();
    });

    const pickHandle = human.on?.("scene.picked", () => {
      // Intentionally do nothing because picking is disabled,
      // and if it slips through, we don't care because objects are painted using scene.color.
    });

    return () => {
      isActive = false;
      frame.removeEventListener("load", runHighlightSequence);
      if (readyHandle && human.off) {
        human.off(readyHandle);
      }
      if (pickHandle && human.off) {
        human.off(pickHandle);
      }
    };
  }, [viewerUrl, selectedHighlight]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-header">
          <h1>Model Explorer</h1>
          <p className="sidebar-copy">
            Pick an anatomy model from the list to load it in the viewer.
          </p>
          {selectedHighlight || highlightStatus ? (
            <div className="inspector-card">
              <p className="inspector-label">Highlight Information</p>
              <p className="inspector-value">
                Click any part of the model to highlight it.
              </p>
              {selectedHighlight ? (
                <p className="inspector-meta">
                  Default Target: {selectedHighlight.label}
                </p>
              ) : null}
              {highlightStatus ? <p className="inspector-meta">{highlightStatus}</p> : null}
            </div>
          ) : null}
        </div>

        <nav className="model-list" aria-label="BioDigital models">
          {models.map((model) => {
            const isSelected = model.id === selectedModelId;
            return (
              <button
                key={model.id}
                type="button"
                className={`model-button ${isSelected ? "selected" : ""}`}
                onClick={() => setSelectedModelId(model.id)}
              >
                <span className="model-name">{model.name}</span>
                <span className="model-meta">{model.category}</span>
              </button>
            );
          })}
        </nav>
      </aside>

      <main className="viewer-panel">
        <header className="viewer-header">
          <div>
            <p className="viewer-label">Selected model</p>
            <h2>{selectedModel?.name || "No model selected"}</h2>
          </div>
          <div className={`status-pill ${status}`}>{statusLabels[status]}</div>
        </header>

        {errorMessage ? <p className="error-banner">{errorMessage}</p> : null}

        {viewerUrl ? (
          <div className="viewer-frame-shell">
            <iframe
              id={WIDGET_ID}
              ref={iframeRef}
              title={selectedModel?.name || "BioDigital Viewer"}
              src={viewerUrl}
              className="viewer-frame"
              allow="fullscreen"
            />
            <div className="viewer-logo-mask" aria-hidden="true" />
          </div>
        ) : (
          <div className="viewer-placeholder">
            <p>Configure your API credentials, then choose a model.</p>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
