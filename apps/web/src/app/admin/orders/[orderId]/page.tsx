import { AdminOrderDetailPage } from "@/components/admin/AdminPages";

export default async function Page({ params }: { params: Promise<{ orderId: string }> }) {
  const { orderId } = await params;
  return <AdminOrderDetailPage orderId={orderId} />;
}
