# Shellverse

> **One place to manage all your Quickshells.**

Shellverse is a centralized manager for running, switching, updating, and maintaining multiple [Quickshell](https://github.com/quickshell-mirror/quickshell) shells from a single environment.

Instead of treating each shell as a separate setup, Shellverse brings them together under one unified management layer.

<p align="center">
  <img src="assets/hero/hero.png" alt="Shellverse">
</p>

---

## ✨ Features

- 🖥️ **Multi-Shell Management**  
  Manage multiple Quickshell configurations from one place.

- 🔄 **Instant Shell Switching**  
  Switch between installed shells without changing your primary desktop configuration.

- 📦 **Shell Updates**  
  Keep individual shells updated directly from their upstream repositories.

- 🎯 **Version / Commit Selection**  
  Update a shell to a specific commit or tag when you need a particular version.

- ↩️ **Rollback**  
  Return to a previous commit whenever an update breaks something. Because software occasionally enjoys betrayal.

- ⚙️ **Centralized Configuration**  
  Manage Shellverse-related settings without modifying every shell individually.

- 🧩 **Independent Shells**  
  Each shell remains its own upstream project and repository.

---

## 🐚 Supported Shells

| Shell | Status |
|---|---|
| Caelestia | 🟢 Supported |
| Dux | 🟢 Supported |
| Illogical Impulse | 🟢 Supported |
| Noctalia | 🟢 Supported |
| Serpantinum | 🟢 Supported |
| Tide Island | 🟢 Supported |

More shells can be added without changing the core architecture.

---

## 🎨 Shell Showcase

### Caelestia
![Caelestia](assets/shells/caelestia.png)

### Dux
![Dux](assets/shells/dux.png)

### Illogical Impulse
![Illogical Impulse](assets/shells/illogical-impulse.png)

### Noctalia
![Noctalia](assets/shells/noctalia.png)

### Serpantinum
![Serpantinum](assets/shells/serpantinum.png)

### Tide Island
![Tide Island](assets/shells/tide-island.png)

---

## 🖥️ Interface

Shellverse provides a centralized interface for managing the environment.

| Appearance | Keybinds |
|---|---|
| ![Appearance](assets/ui/appearance.png) | ![Binds](assets/ui/binds.png) |

| Shell Switcher | Updates |
|---|---|
| ![Switcher](assets/ui/switcher.png) | ![Updates](assets/ui/updates.png) |

---

## 🔄 Update & Rollback

Shellverse is designed around **Git-based shell management**.

A shell can be:

```text
Update
   ↓
Latest upstream version
```

or pinned to a specific version:

```text
Repository
   ├── Latest
   ├── Tag
   └── Commit
          ↓
      Selected version
```

If an update causes problems:

```text
Current version
      ↓
   Rollback
      ↓
Previous working version
```

This allows experimentation without permanently losing a known-good configuration.

---

## 🏗️ Architecture

Shellverse acts as the management layer while the individual shells remain independent.

```text
                         Shellverse
                             │
              ┌──────────────┼──────────────┐
              │              │              │
          Switching       Updates        Settings
              │              │              │
              └──────────────┼──────────────┘
                             │
        ┌────────────┬───────┴───────┬────────────┐
        │            │               │            │
    Caelestia       Dux       Illogical       Noctalia
                                Impulse
        │            │               │            │
        └────────────┴───────┬───────┴────────────┘
                             │
                    Quickshell Environment
```

Shellverse does **not** attempt to replace the individual shell projects. It manages them.

---

## 🚀 Installation

> Installation instructions are currently being finalized.

### Requirements

- Linux
- [Quickshell](https://github.com/quickshell-mirror/quickshell)
- Git
- A compatible Wayland compositor
- One or more supported Quickshell configurations

---

## ⚡ Usage

After installation, Shellverse provides a central interface for:

```text
Shellverse
│
├── Shells
│   ├── Launch
│   ├── Switch
│   └── Manage
│
├── Updates
│   ├── Update
│   ├── Commit
│   ├── Tag
│   └── Rollback
│
└── Settings
    ├── Appearance
    └── Keybinds
```

---

## 🛠️ Development

Clone the repository:

```bash
git clone https://github.com/Savant-commits/shellverse.git
cd shellverse
```

Development documentation will be added as the project evolves.

---

## 🗺️ Roadmap

- [x] Multi-shell support
- [x] Shell switching
- [x] Shell update management
- [x] Commit-based version selection
- [x] Rollback support
- [ ] Automatic backup system
- [ ] Shell health checks
- [ ] Dependency detection
- [ ] Update preview / changelog viewer
- [ ] More shell integrations
- [ ] Improved recovery tools

---

## 🤝 Contributing

Contributions, bug reports, shell integrations, and feature ideas are welcome.

See `CONTRIBUTING.md` for development guidelines.

---

## 📜 License

See `LICENSE` for licensing information.

---

## ⭐ Credits

Shellverse builds on the work of the developers and communities behind the individual Quickshell projects it manages.

Special thanks to the developers of the supported shells and the [Quickshell](https://github.com/quickshell-mirror/quickshell) project.

---

<p align="center">
  <b>Shellverse</b><br>
  One place. Multiple shells. Complete control.
</p>
