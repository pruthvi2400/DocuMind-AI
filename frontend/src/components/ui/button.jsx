import React from "react";

// A small shadcn-style button with explicit variants and native button props.
export function Button({ variant = "default", className = "", ...props }) {
  return (
    <button
      type="button"
      className={"btn " + variant + " " + className}
      {...props}
    />
  );
}
