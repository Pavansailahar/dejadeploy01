"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

interface MemoryContextValue {
  memoryEnabled: boolean;
  setMemoryEnabled: (enabled: boolean) => void;
  toggleMemory: () => void;
}

const MemoryContext = createContext<MemoryContextValue>({
  memoryEnabled: true,
  setMemoryEnabled: () => {},
  toggleMemory: () => {},
});

export function MemoryProvider({ children }: { children: React.ReactNode }) {
  const [memoryEnabled, setMemoryEnabledState] = useState(true);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("dejadeploy_memory_enabled");
      if (saved === "false") setMemoryEnabledState(false);
    } catch {
      // ignore storage errors
    }
  }, []);

  const setMemoryEnabled = (enabled: boolean) => {
    setMemoryEnabledState(enabled);
    try {
      localStorage.setItem("dejadeploy_memory_enabled", String(enabled));
    } catch {
      // ignore storage errors
    }
  };

  const toggleMemory = () => setMemoryEnabled(!memoryEnabled);

  return (
    <MemoryContext.Provider value={{ memoryEnabled, setMemoryEnabled, toggleMemory }}>
      {children}
    </MemoryContext.Provider>
  );
}

export function useMemoryMode() {
  return useContext(MemoryContext);
}
