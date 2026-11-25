import type { Filters } from "./api/filters.ts";

export interface SuggestionChip {
  label: string;
  preset: Partial<Filters>;
}

export const SUGGESTION_CHIPS: SuggestionChip[] = [
  {
    label: "Elementary Math",
    preset: {
      subject: "Math",
      grade_band: "3-5",
    },
  },
  {
    label: "Middle School Science",
    preset: {
      subject: "Science",
      grade_band: "6-8",
    },
  },
  {
    label: "High School ELA",
    preset: {
      subject: "ELA / Reading",
      grade_band: "9-12",
    },
  },
  {
    label: "Short Activities",
    preset: {
      resource_type: "activity",
      duration: "lt20",
    },
  },
];
