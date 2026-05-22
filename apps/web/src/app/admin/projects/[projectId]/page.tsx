import { AdminProjectDetailPage } from "@/components/admin/AdminPages";

export default async function Page({ params }: { params: Promise<{ projectId: string }> }) {
  const { projectId } = await params;
  return <AdminProjectDetailPage projectId={projectId} />;
}
