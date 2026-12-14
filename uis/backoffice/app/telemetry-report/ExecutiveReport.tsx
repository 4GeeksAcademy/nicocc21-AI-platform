"use client";

import type { ComponentType } from "react";

export default function ExecutiveReport({ technicalReport: TechnicalReport }: { technicalReport: ComponentType }) {
  return <TechnicalReport />;
}