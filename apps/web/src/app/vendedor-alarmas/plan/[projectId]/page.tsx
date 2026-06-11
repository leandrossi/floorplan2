import { PlanJourney } from "@/components/journey/PlanJourney";

export default async function Page({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <PlanJourney expectedEntryContext="assisted_sales" projectId={projectId} />;
}
