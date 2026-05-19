"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

interface TabsContextValue {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

const TabsContext = React.createContext<TabsContextValue | undefined>(undefined);

interface TabsProps {
  defaultValue?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  children: React.ReactNode;
  className?: string;
}

export function Tabs({ defaultValue, value, onValueChange, children, className }: TabsProps) {
  const [internalActiveTab, setInternalActiveTab] = React.useState(defaultValue || "");
  
  const activeTab = value !== undefined ? value : internalActiveTab;
  const setActiveTab = onValueChange || setInternalActiveTab;

  return (
    <TabsContext.Provider value={{ activeTab, setActiveTab }}>
      <div className={cn("w-full", className)}>
        {children}
      </div>
    </TabsContext.Provider>
  );
}

interface TabsListProps {
  children: React.ReactNode;
  className?: string;
}

export function TabsList({ children, className }: TabsListProps) {
  return (
    <div className={cn("flex w-full gap-2", className)}>
      {children}
    </div>
  );
}

interface TabsTriggerProps {
  value: string;
  children: React.ReactNode;
  className?: string;
  variant?: "pm" | "architect" | "developer";
  disabled?: boolean;
  title?: string;
}

export function TabsTrigger({ value, children, className, variant = "pm", disabled = false, title }: TabsTriggerProps) {
  const context = React.useContext(TabsContext);
  if (!context) {
    throw new Error("TabsTrigger must be used within a Tabs component");
  }

  const { activeTab, setActiveTab } = context;
  const isActive = activeTab === value;

  const getVariantStyles = () => {
    if (disabled) {
      return "text-muted-foreground/50 bg-muted/20 border-border/30 cursor-not-allowed opacity-50";
    }
    if (!isActive) {
      return "text-muted-foreground bg-muted/30 border-border/50 hover:bg-muted/50 hover:text-yellow-400 hover:border-yellow-400/30 hover:shadow-lg hover:shadow-yellow-400/10";
    }

    // Todos los tabs activos usan amarillo corporativo (consistencia de marca)
    return "gradient-yellow text-black dark:text-black border-yellow-400/60 shadow-lg shadow-yellow-400/30 font-semibold ring-1 ring-yellow-400/20";
  };

  return (
    <button
      onClick={() => {
        if (!disabled) {
          setActiveTab(value);
        }
      }}
      disabled={disabled}
      title={title}
      className={cn(
        "px-4 py-2 text-sm font-medium transition-all duration-200 rounded-lg border",
        disabled ? "cursor-not-allowed" : "cursor-pointer",
        "focus:outline-none",
        !disabled && "hover:scale-105 active:scale-95",
        getVariantStyles(),
        className
      )}
    >
      {children}
    </button>
  );
}

interface TabsContentProps {
  value: string;
  children: React.ReactNode;
  className?: string;
}

export function TabsContent({ value, children, className }: TabsContentProps) {
  const context = React.useContext(TabsContext);
  if (!context) {
    throw new Error("TabsContent must be used within a Tabs component");
  }

  const { activeTab } = context;

  if (activeTab !== value) {
    return null;
  }

  return (
    <div className={cn("w-full h-full", className)}>
      {children}
    </div>
  );
}
