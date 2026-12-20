// Kubernetes proxies /api to FastAPI; Vite keeps the local backend default.
window.ADO_MCP_CONFIG = Object.freeze({ apiBaseUrl: window.location.port === "5173" ? "http://localhost:8000" : "" });
