import "./globals.css";

export const metadata = {
  title: "FintelliSBS",
  description: "Consulta datos financieros de la SBS Peru en lenguaje natural",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
