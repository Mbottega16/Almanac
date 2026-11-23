import { useEffect, useRef, useState } from "react";
import type { Resource } from "../api/client";
import type { Filters } from "../api/filters";
import {
  copyToClipboard,
  downloadFile,
  generateExportFilename,
  serializeToCsv,
  serializeToMarkdown,
} from "../exportBundle";

export interface ExportDropdownProps {
  resources: Resource[];
  filters?: Partial<Filters>;
  disabled?: boolean;
}

export default function ExportDropdown({
  resources,
  filters,
  disabled = false,
}: ExportDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const copyTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const count = resources.length;
  const isActionDisabled = disabled || count === 0;

  useEffect(() => {
    return () => {
      if (copyTimeoutRef.current) {
        clearTimeout(copyTimeoutRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!isOpen) return;

    const handlePointerDown = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  const handleExportMarkdown = () => {
    if (count === 0) return;
    const md = serializeToMarkdown(resources, filters);
    const filename = generateExportFilename("lesson-bundle", "md", filters);
    downloadFile(filename, md, "text/markdown;charset=utf-8");
    setIsOpen(false);
  };

  const handleExportCsv = () => {
    if (count === 0) return;
    const csv = serializeToCsv(resources);
    const filename = generateExportFilename("lesson-bundle", "csv", filters);
    downloadFile(filename, csv, "text/csv;charset=utf-8");
    setIsOpen(false);
  };

  const handleCopyMarkdown = async () => {
    if (count === 0) return;
    const md = serializeToMarkdown(resources, filters);
    const success = await copyToClipboard(md);
    if (success) {
      setCopied(true);
      if (copyTimeoutRef.current) clearTimeout(copyTimeoutRef.current);
      copyTimeoutRef.current = setTimeout(() => {
        setCopied(false);
      }, 2000);
    }
  };

  return (
    <div
      ref={containerRef}
      className={`export-dropdown${isOpen ? " is-open" : ""}`}
    >
      <button
        ref={triggerRef}
        type="button"
        className="export-dropdown-trigger"
        onClick={() => setIsOpen((prev) => !prev)}
        disabled={isActionDisabled}
        aria-haspopup="true"
        aria-expanded={isOpen}
        aria-controls="export-dropdown-menu"
        aria-label="Export lesson bundle"
        title={
          isActionDisabled
            ? "No results to export"
            : `Export ${count} active result${count === 1 ? "" : "s"}`
        }
      >
        <span className="export-dropdown-icon" aria-hidden="true">
          ⤓
        </span>
        <span>Export</span>
        <span className="export-dropdown-caret" aria-hidden="true">
          ▾
        </span>
      </button>

      {isOpen && (
        <div
          id="export-dropdown-menu"
          className="export-dropdown-menu"
          role="menu"
          aria-label="Export lesson bundle"
        >
          <div className="export-dropdown-header">
            <span>
              {count} resource{count === 1 ? "" : "s"} in bundle
            </span>
          </div>

          <button
            type="button"
            role="menuitem"
            className="export-dropdown-item"
            onClick={handleExportMarkdown}
          >
            <span className="export-item-title">Markdown (.md)</span>
            <span className="export-item-desc">
              Formatted with titles, URLs, duration &amp; UDL rationale
            </span>
          </button>

          <button
            type="button"
            role="menuitem"
            className="export-dropdown-item"
            onClick={handleExportCsv}
          >
            <span className="export-item-title">CSV spreadsheet (.csv)</span>
            <span className="export-item-desc">
              Structured table for Excel, Google Sheets, or Numbers
            </span>
          </button>

          <button
            type="button"
            role="menuitem"
            className={`export-dropdown-item${copied ? " is-copied" : ""}`}
            onClick={handleCopyMarkdown}
          >
            <span className={`export-item-title${copied ? " export-item-copied" : ""}`}>
              {copied ? "✓ Copied to clipboard!" : "Copy Markdown"}
            </span>
            <span className="export-item-desc">
              Quickly paste into your lesson plan, LMS, or notes
            </span>
          </button>

          <button
            type="button"
            role="menuitem"
            className="export-dropdown-item"
            onClick={() => {
              setIsOpen(false);
              window.print();
            }}
          >
            <span className="export-item-title">Print cards (or PDF)</span>
            <span className="export-item-desc">
              Clean printable cards with expanded details and visible URLs
            </span>
          </button>
        </div>
      )}
    </div>
  );
}
