import SwiftUI

/// The six themes from spec.md, with the palettes the Python app used.
enum AppTheme: String, CaseIterable, Identifiable {
    case system = "System"
    case dark = "Dark"
    case light = "Light"
    case forest = "Forest green / Light creme"
    case purple = "Black / Dark purple"
    case byu = "BYU blue / Silver gray"

    var id: String { rawValue }

    /// nil follows the operating system.
    var colorScheme: ColorScheme? {
        switch self {
        case .system: nil
        case .dark, .purple: .dark
        case .light, .forest, .byu: .light
        }
    }

    func palette(for scheme: ColorScheme) -> Palette {
        switch self {
        case .system: scheme == .dark ? AppTheme.dark.palette(for: .dark) : AppTheme.light.palette(for: .light)
        case .light:
            Palette(background: "#f7f8fa", panel: "#ffffff", surface: "#edf1f5", accent: "#336b9f",
                    text: "#17202a", muted: "#4b5563", border: "#c7d0da", watermark: "#d5dbe2")
        case .dark:
            Palette(background: "#151a21", panel: "#202832", surface: "#2a3542", accent: "#5d9bd3",
                    text: "#edf3f8", muted: "#b9c5d1", border: "#536271", watermark: "#38434f")
        case .forest:
            Palette(background: "#f5f0df", panel: "#fffaf0", surface: "#e4eddc", accent: "#2f6b50",
                    text: "#1e3329", muted: "#53665a", border: "#b8cbb5", watermark: "#d3dcc5")
        case .purple:
            Palette(background: "#121116", panel: "#211b2b", surface: "#30243e", accent: "#9b72c4",
                    text: "#f3edf8", muted: "#c7b9d2", border: "#68527a", watermark: "#3a2e4a")
        case .byu:
            Palette(background: "#dfe3e8", panel: "#ffffff", surface: "#dce2e8", accent: "#002e5d",
                    text: "#17212b", muted: "#536170", border: "#b7c1cc", watermark: "#b9c5d1")
        }
    }
}

struct Palette {
    var background: Color, panel: Color, surface: Color, accent: Color
    var text: Color, muted: Color, border: Color, watermark: Color

    init(background: String, panel: String, surface: String, accent: String,
         text: String, muted: String, border: String, watermark: String) {
        self.background = Color(hex: background)
        self.panel = Color(hex: panel)
        self.surface = Color(hex: surface)
        self.accent = Color(hex: accent)
        self.text = Color(hex: text)
        self.muted = Color(hex: muted)
        self.border = Color(hex: border)
        self.watermark = Color(hex: watermark)
    }
}

extension Color {
    init(hex: String) {
        let value = UInt32(hex.trimmingCharacters(in: CharacterSet(charactersIn: "#")), radix: 16) ?? 0
        self.init(
            red: Double((value >> 16) & 0xff) / 255,
            green: Double((value >> 8) & 0xff) / 255,
            blue: Double(value & 0xff) / 255)
    }

    var hexString: String {
        let ns = NSColor(self).usingColorSpace(.sRGB) ?? .gray
        return String(format: "#%02x%02x%02x",
                      Int(ns.redComponent * 255), Int(ns.greenComponent * 255), Int(ns.blueComponent * 255))
    }
}

private struct PaletteKey: EnvironmentKey {
    static let defaultValue = AppTheme.light.palette(for: .light)
}

extension EnvironmentValues {
    var palette: Palette {
        get { self[PaletteKey.self] }
        set { self[PaletteKey.self] = newValue }
    }
}

/// Primary action button styled with the theme accent; keeps a visible focus ring.
struct AccentButtonStyle: ButtonStyle {
    @Environment(\.palette) private var palette
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .padding(.horizontal, 18)
            .padding(.vertical, 10)
            .foregroundStyle(.white)
            .background(palette.accent.opacity(isEnabled ? (configuration.isPressed ? 0.75 : 1) : 0.4),
                        in: RoundedRectangle(cornerRadius: 10))
    }
}
