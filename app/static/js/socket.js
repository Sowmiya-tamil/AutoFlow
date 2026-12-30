/**
 * Shared Socket.IO client wrapper for AutoFlow.
 * Uses authenticated session cookies and enforces server-side room permissions.
 * Deduplicates listeners and tracks connection / reconnection state.
 */
window.AutoFlowSocket = (() => {
  let socket = null;
  const boundHandlers = new Map();
  const stateListeners = new Set();
  let currentState = "disconnected";

  function _setState(state) {
    currentState = state;
    stateListeners.forEach((cb) => {
      try {
        cb(state);
      } catch (_err) {
        // Ignore subscriber UI error
      }
    });
  }

  function connect() {
    if (!socket && typeof io !== "undefined") {
      socket = io("/", {
        withCredentials: true,
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 1500,
        reconnectionDelayMax: 10000,
      });

      socket.on("connect", () => _setState("connected"));
      socket.on("disconnect", () => _setState("disconnected"));
      socket.on("connect_error", () => _setState("error"));
      socket.io.on("reconnect_attempt", () => _setState("reconnecting"));
      socket.io.on("reconnect", () => _setState("connected"));
    }
    return socket;
  }

  function getState() {
    return currentState;
  }

  function onStateChange(callback) {
    stateListeners.add(callback);
    callback(currentState);
    return () => stateListeners.delete(callback);
  }

  function joinBranch(branchId) {
    const client = connect();
    if (client && branchId) {
      client.emit("join_branch", { branch_id: Number(branchId) });
    }
  }

  function leaveBranch(branchId) {
    if (socket && branchId) {
      socket.emit("leave_branch", { branch_id: Number(branchId) });
    }
  }

  function joinAllBranches() {
    const client = connect();
    if (client) {
      client.emit("join_all_branches");
    }
  }

  function joinJob(jobCardId) {
    const client = connect();
    if (client && jobCardId) {
      client.emit("join_job", { job_card_id: Number(jobCardId) });
    }
  }

  function leaveJob(jobCardId) {
    if (socket && jobCardId) {
      socket.emit("leave_job", { job_card_id: Number(jobCardId) });
    }
  }

  function on(eventName, handler, key = null) {
    const client = connect();
    if (!client) return;
    const dedupeKey = key ? `${eventName}::${key}` : null;
    if (dedupeKey && boundHandlers.has(dedupeKey)) {
      client.off(eventName, boundHandlers.get(dedupeKey));
    }
    client.on(eventName, handler);
    if (dedupeKey) {
      boundHandlers.set(dedupeKey, handler);
    }
  }

  function off(eventName, handler, key = null) {
    if (!socket) return;
    const dedupeKey = key ? `${eventName}::${key}` : null;
    if (dedupeKey && boundHandlers.has(dedupeKey)) {
      socket.off(eventName, boundHandlers.get(dedupeKey));
      boundHandlers.delete(dedupeKey);
    } else if (handler) {
      socket.off(eventName, handler);
    }
  }

  function disconnect() {
    if (socket) {
      socket.disconnect();
      socket = null;
      boundHandlers.clear();
      _setState("disconnected");
    }
  }

  return {
    connect,
    disconnect,
    getState,
    onStateChange,
    joinBranch,
    leaveBranch,
    joinAllBranches,
    joinJob,
    leaveJob,
    on,
    off,
  };
})();
