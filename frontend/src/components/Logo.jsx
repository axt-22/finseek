export default function Logo({ size = 28 }) {
  return (
    <img
      src="/logo-mark.svg"
      alt=""
      width={size}
      height={size}
      className="logo-mark"
      draggable={false}
    />
  );
}
