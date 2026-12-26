/** Shapes returned by the API. They mirror backend/app/schemas. */

export type Role = "viewer" | "researcher" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface Session {
  access_token: string;
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface TrialSummary {
  nct_id: string;
  brief_title: string;
  overall_status: string;
  study_type: string | null;
  phases: string[];
  sponsor_name: string | null;
  conditions: string[];
  countries: string[];
  enrollment_count: number | null;
  enrollment_type: string | null;
  start_date: string | null;
  primary_completion_date: string | null;
  completion_date: string | null;
  last_update_posted: string | null;
  has_results: boolean;
}

export interface TrialDetail extends TrialSummary {
  official_title: string | null;
  acronym: string | null;
  brief_summary: string | null;
  allocation: string | null;
  intervention_model: string | null;
  masking: string | null;
  primary_purpose: string | null;
  sponsor_class: string | null;
  keywords: string[];
  location_count: number;
  interventions: { type: string | null; name: string; description: string | null }[];
  primary_outcomes: { measure: string; time_frame: string | null }[];
  eligibility_criteria: string | null;
  sex: string | null;
  minimum_age: string | null;
  maximum_age: string | null;
  healthy_volunteers: boolean | null;
  synced_at: string;
}

export interface Comparison {
  trials: TrialDetail[];
  differing_fields: string[];
  shared_conditions: string[];
  shared_countries: string[];
}

export interface Facets {
  countries: string[];
  total_trials: number;
  last_synced_at: string | null;
}

export interface Count {
  label: string;
  count: number;
}

export interface YearTrend {
  year: number;
  trials: number;
  actual_enrollment: number;
  estimated_enrollment: number;
  median_enrollment: number | null;
}

export interface Overview {
  total_trials: number;
  recruiting_trials: number;
  trials_with_results: number;
  total_enrollment: number;
  median_enrollment: number | null;
  by_status: Count[];
  by_phase: { phase: string; trials: number; median_enrollment: number | null }[];
  by_sponsor_class: Count[];
  enrollment_by_year: YearTrend[];
  top_conditions: Count[];
  top_sponsors: Count[];
  top_countries: Count[];
}

export interface CollectionSummary {
  id: string;
  name: string;
  description: string;
  created_at: string;
  trial_ids: string[];
}

export interface CollectionDetail extends Omit<CollectionSummary, "trial_ids"> {
  items: { trial: TrialSummary; note: string; added_at: string }[];
}

export interface ImportJob {
  id: string;
  condition: string | null;
  term: string | null;
  max_studies: number;
  status: "queued" | "running" | "succeeded" | "failed";
  total_available: number | null;
  processed: number;
  skipped: number;
  error: string | null;
  created_at: string;
}

export interface Answer {
  passages: { text: string; sources: { nct_id: string | null; quote: string }[] }[];
  filters: Record<string, string | string[] | number | boolean | null>;
  total_matches: number;
  trials_read: string[];
}
