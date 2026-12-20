

https://github.com/user-attachments/assets/49ca3300-86b8-44ac-a222-799121d7f1ff



https://github.com/user-attachments/assets/ada89757-c86a-4be2-bb86-5f9af1329083



https://github.com/user-attachments/assets/35eefc60-6f4d-40ff-9023-9f04d577eae9



https://github.com/user-attachments/assets/b7afd1f2-b884-45ea-8836-d1d95cd05a4a







https://github.com/user-attachments/assets/987f0584-b317-4d2a-afa6-2f882638566b



https://github.com/user-attachments/assets/823405e5-98a7-4db9-b636-e55e7022b542





# Shellverse

> **One place to manage all your Quickshells.**

Shellverse is a centralized manager for running, switching, updating, and maintaining multiple [Quickshell](https://github.com/quickshell-mirror/quickshell) shells from a single environment.

Instead of treating each shell as a separate setup, Shellverse brings them together under one unified management layer.

<p align="center">
  <img src="assets/hero/hero.png" alt="Shellverse" width="520">
</p>

---

## 🎬 Shellverse in Action

<table>
<tr>
<td width="50%" align="center">

**Shellverse**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/hero/shellverse.mp4" controls muted loop width="100%"></video>

</td>
<td width="50%" align="center">

**Caelestia**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/caelestia.mp4" controls muted loop width="100%"></video>

</td>
</tr>
<tr>
<td width="50%" align="center">

**Dux**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/dux.mp4" controls muted loop width="100%"></video>

</td>
<td width="50%" align="center">

**Illogical Impulse**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/illogical-impulse.mp4" controls muted loop width="100%"></video>

</td>
</tr>
<tr>
<td width="50%" align="center">

**Noctalia**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/noctalia.mp4" controls muted loop width="100%"></video>

</td>
<td width="50%" align="center">

**Serpantinum**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/serpantinum.mp4" controls muted loop width="100%"></video>

</td>
</tr>
<tr>
<td width="50%" align="center">

**Tide Island**

<video src="https://raw.githubusercontent.com/Savant-commits/shellverse/main/assets/videos/tide-island.mp4" controls muted loop width="100%"></video>

</td>
<td width="50%"></td>
</tr>
</table>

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

<table>
<tr>
<td align="center">

**Caelestia**

<img src="assets/shells/caelestia.png" alt="Caelestia" width="260">

</td>
<td align="center">

**Dux**

<img src="assets/shells/dux.png" alt="Dux" width="260">

</td>
</tr>
<tr>
<td align="center">

**Illogical Impulse**

<img src="assets/shells/illogical-impulse.png" alt="Illogical Impulse" width="260">

</td>
<td align="center">

**Noctalia**

<img src="assets/shells/noctalia.png" alt="Noctalia" width="260">

</td>
</tr>
<tr>
<td align="center">

**Serpantinum**

<img src="assets/shells/serpantinum.png" alt="Serpantinum" width="260">

</td>
<td align="center">

**Tide Island**

<img src="assets/shells/tide-island.png" alt="Tide Island" width="260">

</td>
</tr>
</table>

---

## 🖥️ Interface

Shellverse provides a centralized interface for managing the environment.

| Appearance | Keybinds |
|---|---|
| <img src="assets/ui/appearance.png" alt="Appearance" width="300"> | <img src="assets/ui/binds.png" alt="Binds" width="300"> |

| Shell Switcher | Updates |
|---|---|
| <img src="assets/ui/switcher.png" alt="Switcher" width="300"> | <img src="assets/ui/updates.png" alt="Updates" width="300"> |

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
