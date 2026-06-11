import { LegacyPlanRedirect } from "@/components/journey/LegacyPlanRedirect";

export default async function Page({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <LegacyPlanRedirect projectId={projectId} />;
}
