"use client";

import type { FormEvent } from "react";

import type { GeneratedFloorplanCandidate, GeneratedFloorplanFormValues, ProjectFloor } from "@/lib/types";
import { assetUrl } from "@/lib/assetUrl";
import { Button } from "@/components/ui/Button";

import {
  catalogFieldsForFloor,
  normalizeCatalogProfile,
} from "./catalogFloorProfiles";
import { RoomCountStepper } from "./RoomCountStepper";
import styles from "./Journey.module.css";

type GeneratedFloorplanFormProps = {
  floors: ProjectFloor[];
  profiles: GeneratedFloorplanFormValues[];
  candidates: GeneratedFloorplanCandidate[];
  coverageStatus: "full" | "partial" | "similar" | "none" | null;
  searching: boolean;
  selecting: boolean;
  searched: boolean;
  allFloorsConfigured: boolean;
  onProfilesChange: (profiles: GeneratedFloorplanFormValues[]) => void;
  onSearch: () => void;
  onSelect: (candidateId: string) => void;
};

function floorSectionLabel(floor: ProjectFloor) {
  return floor.floor_index === 0 ? "Ground floor" : `Floor ${floor.floor_index}`;
}

export function GeneratedFloorplanForm({
  floors,
  profiles,
  candidates,
  coverageStatus,
  searching,
  selecting,
  searched,
  allFloorsConfigured,
  onProfilesChange,
  onSearch,
  onSelect,
}: GeneratedFloorplanFormProps) {
  const multiFloor = floors.length > 1;

  function updateProfile(index: number, values: GeneratedFloorplanFormValues) {
    const next = [...profiles];
    next[index] = normalizeCatalogProfile(index, values);
    onProfilesChange(next);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSearch();
  }

  return (
    <div className={styles.templateSelector}>
      <p className={styles.muted}>
        Enter room counts {multiFloor ? "for each floor" : "for your home"} and we will show matching catalog plans.
      </p>
      <form onSubmit={handleSubmit}>
        {floors.map((floor, index) => {
          const profile = profiles[index] ?? profiles[0];
          return (
            <div key={floor.floor_id} className={styles.toolSection}>
              {multiFloor ? <h3>{floorSectionLabel(floor)}</h3> : null}
              <div className={styles.templateCounts}>
                {catalogFieldsForFloor(floor.floor_index).map((field) => (
                  <RoomCountStepper
                    key={field.key}
                    label={field.label}
                    value={profile?.[field.key] ?? 0}
                    max={field.max}
                    onChange={(value) =>
                      updateProfile(index, {
                        ...profile,
                        [field.key]: value,
                      })
                    }
                  />
                ))}
              </div>
            </div>
          );
        })}
        <div className={styles.actions}>
          <Button type="submit" disabled={searching || selecting || allFloorsConfigured}>
            {searching ? "Searching..." : allFloorsConfigured ? "Plans ready" : "Search"}
          </Button>
        </div>
      </form>

      {searched && !searching && coverageStatus === "similar" && candidates.length > 0 ? (
        <p className={styles.muted} role="status">
          We couldn&apos;t find an exact match for those room counts. Here are {candidates.length} similar{" "}
          {floors.length}-floor plans from the catalog.
        </p>
      ) : null}

      {searched && !searching && coverageStatus === "partial" && candidates.length > 0 ? (
        <p className={styles.muted} role="status">
          We found {candidates.length} exact plans for this combination. The catalog has limited options for this
          profile.
        </p>
      ) : null}

      {searched && !searching && candidates.length === 0 && coverageStatus === "none" ? (
        <p className={styles.muted} role="status">
          We couldn&apos;t find a {floors.length}-floor home matching those room counts. Try adjusting the numbers or
          upload your own plans.
        </p>
      ) : null}

      {searched && !searching && candidates.length > 0 ? (
        <>
          {coverageStatus !== "similar" ? (
            <p className={styles.muted} role="status">
              Pick a catalog plan. We process it the same way as an uploaded file.
            </p>
          ) : null}
          <div className={styles.templateResults}>
            {candidates.map((candidate) => {
              const matchLabel = candidate.match_quality === "exact" ? "exact match" : "similar match";
              return (
              <article key={candidate.candidate_id} className={styles.templateCard}>
                <div className={styles.templatePreviewFrame}>
                  {candidate.sample_floor_count > 1 ? (
                    <div
                      className={styles.catalogPreviewGrid}
                      data-floors={String(candidate.sample_floor_count)}
                    >
                      {(candidate.preview_urls.length > 0
                        ? candidate.preview_urls
                        : candidate.preview_url
                          ? [candidate.preview_url]
                          : []
                      ).map((previewUrl, previewIndex) => (
                        <div key={`${candidate.candidate_id}-${previewIndex}`} className={styles.catalogPreviewCell}>
                          <img
                            src={assetUrl(previewUrl)}
                            alt={`Candidate ${candidate.rank}, ${floorSectionLabel(floors[previewIndex] ?? floors[0])}, ${matchLabel}`}
                            loading="lazy"
                          />
                          <span className={styles.catalogPreviewLabel}>
                            {floors[previewIndex] ? floorSectionLabel(floors[previewIndex]) : `Floor ${previewIndex + 1}`}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : candidate.preview_url ? (
                    <img
                      src={assetUrl(candidate.preview_url)}
                      alt={`Candidate ${candidate.rank}, ${matchLabel}`}
                      className={styles.templatePreview}
                      loading="lazy"
                    />
                  ) : (
                    <div className={styles.templatePreviewPlaceholder} aria-hidden="true" />
                  )}
                </div>
                <div className={styles.templateCardActions}>
                  {candidate.match_quality !== "exact" && candidate.match_explanation ? (
                    <p className={styles.muted}>{candidate.match_explanation}</p>
                  ) : null}
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={selecting || allFloorsConfigured}
                    onClick={() => onSelect(candidate.candidate_id)}
                  >
                    {selecting ? "Processing..." : "Use this plan"}
                  </Button>
                </div>
              </article>
            );
            })}
          </div>
          {!allFloorsConfigured ? (
            <div className={styles.actions}>
              <Button type="button" variant="secondary" disabled={searching} onClick={onSearch}>
                Search again
              </Button>
            </div>
          ) : null}
        </>
      ) : null}

      <p className={styles.muted}>Plans from CubiCasa5K (CC BY-NC 4.0).</p>
    </div>
  );
}
