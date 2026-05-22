import { ConfirmationPage } from "@/components/journey/ConfirmationPage";

export default async function Page({ params }: { params: Promise<{ orderId: string }> }) {
  const { orderId } = await params;
  return <ConfirmationPage orderId={orderId} />;
}
