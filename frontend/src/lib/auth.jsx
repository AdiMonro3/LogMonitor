// Auth context: holds the current tenant API key and exposes connect/disconnect.
// The key persists in localStorage (see lib/api.js) so a reload stays signed in.

import { createContext, useContext, useState } from "react";
import { getApiKey, setApiKey } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [apiKey, setKeyState] = useState(getApiKey());

  const connect = (key) => {
    setApiKey(key);
    setKeyState(key);
  };
  const disconnect = () => {
    setApiKey("");
    setKeyState("");
  };

  return (
    <AuthContext.Provider value={{ apiKey, connected: !!apiKey, connect, disconnect }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
