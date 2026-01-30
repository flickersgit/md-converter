import SwiftUI
import AppKit
import UniformTypeIdentifiers

@main
struct MDConverterApp: App {
    var body: some Scene {
        WindowGroup { ContentView() }
            .windowStyle(.hiddenTitleBar)
            .windowResizability(.contentSize)
    }
}

struct ContentView: View {
    @State private var selectedFiles: [URL] = []
    @State private var outputFormat = "pdf"
    @State private var fontSize = "normal"
    @State private var orientation = "portrait"
    @State private var includeToc = false
    @State private var useRestructure = false
    @State private var isConverting = false
    @State private var statusMessage = ""
    @State private var isDragging = false

    var body: some View {
        VStack(spacing: 16) {
            Text("MD Converter").font(.title).fontWeight(.bold)
            Text("Optimized for Supernote Nomad").font(.caption).foregroundColor(.secondary)
            Divider()

            // Drop zone
            ZStack {
                RoundedRectangle(cornerRadius: 12)
                    .stroke(isDragging ? Color.blue : Color.gray.opacity(0.5),
                            style: StrokeStyle(lineWidth: 2, dash: [8]))
                    .background(isDragging ? Color.blue.opacity(0.1) : Color.clear)
                    .cornerRadius(12)

                if selectedFiles.isEmpty {
                    VStack(spacing: 8) {
                        Image(systemName: "doc.badge.plus").font(.system(size: 40)).foregroundColor(.gray)
                        Text("Drop files here or click to select").foregroundColor(.gray)
                    }
                } else {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 4) {
                            ForEach(selectedFiles, id: \.self) { url in
                                HStack {
                                    Image(systemName: "doc.text")
                                    Text(url.lastPathComponent).lineLimit(1)
                                    Spacer()
                                    Button(action: { selectedFiles.removeAll { $0 == url } }) {
                                        Image(systemName: "xmark.circle.fill").foregroundColor(.gray)
                                    }.buttonStyle(.plain)
                                }.padding(.horizontal, 8).padding(.vertical, 2)
                            }
                        }.padding(8)
                    }
                }
            }
            .frame(height: 120)
            .onDrop(of: [.fileURL], isTargeted: $isDragging) { providers in
                handleDrop(providers: providers)
                return true
            }
            .onTapGesture { selectFiles() }

            // Options
            GroupBox {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("Format:").frame(width: 80, alignment: .leading)
                        Picker("", selection: $outputFormat) {
                            Text("PDF").tag("pdf")
                            Text("HTML").tag("html")
                        }.pickerStyle(.segmented)
                    }
                    HStack {
                        Text("Font Size:").frame(width: 80, alignment: .leading)
                        Picker("", selection: $fontSize) {
                            Text("Normal").tag("normal")
                            Text("Small").tag("small")
                            Text("Compact").tag("compact")
                        }.pickerStyle(.segmented)
                    }
                    HStack {
                        Text("Orientation:").frame(width: 80, alignment: .leading)
                        Picker("", selection: $orientation) {
                            Text("Portrait").tag("portrait")
                            Text("Landscape").tag("landscape")
                        }.pickerStyle(.segmented)
                    }
                    Toggle("Include Table of Contents", isOn: $includeToc)
                    Toggle("AI Restructure (for e-ink)", isOn: $useRestructure)
                        .help("Uses AI to optimize document layout for e-ink reading. Requires ANTHROPIC_API_KEY.")
                }.padding(4)
            }

            // Convert button
            Button(action: convert) {
                HStack {
                    if isConverting { ProgressView().scaleEffect(0.7).frame(width: 16, height: 16) }
                    Text(isConverting ? "Converting..." : "Convert")
                }.frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .disabled(selectedFiles.isEmpty || isConverting)

            if !statusMessage.isEmpty {
                Text(statusMessage).font(.caption)
                    .foregroundColor(statusMessage.contains("Error") ? .red : .green)
            }
        }.padding(20).frame(width: 400)
    }

    func selectFiles() {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = true
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [
            UTType(filenameExtension: "md")!,
            UTType(filenameExtension: "markdown")!,
            UTType.html
        ]
        if panel.runModal() == .OK {
            selectedFiles.append(contentsOf: panel.urls)
        }
    }

    func handleDrop(providers: [NSItemProvider]) {
        for provider in providers {
            provider.loadItem(forTypeIdentifier: "public.file-url", options: nil) { item, _ in
                if let data = item as? Data,
                   let url = URL(dataRepresentation: data, relativeTo: nil) {
                    let ext = url.pathExtension.lowercased()
                    if ["md", "markdown", "html", "htm"].contains(ext) {
                        DispatchQueue.main.async {
                            if !selectedFiles.contains(url) { selectedFiles.append(url) }
                        }
                    }
                }
            }
        }
    }

    func convert() {
        isConverting = true
        statusMessage = ""

        DispatchQueue.global(qos: .userInitiated).async {
            var successCount = 0
            var errorCount = 0

            for file in selectedFiles {
                if convertFile(file) { successCount += 1 }
                else { errorCount += 1 }
            }

            DispatchQueue.main.async {
                isConverting = false
                statusMessage = errorCount == 0
                    ? "Converted \(successCount) file(s) successfully"
                    : "Error: \(errorCount) file(s) failed"
            }
        }
    }

    func convertFile(_ url: URL) -> Bool {
        // App is at: Converter/Apps/MD Converter.app
        // venv is at: Converter/venv
        let appPath = Bundle.main.bundlePath
        let converterDir = URL(fileURLWithPath: appPath)
            .deletingLastPathComponent()  // Apps
            .deletingLastPathComponent()  // Converter

        let bashPath = URL(fileURLWithPath: "/bin/bash")
        let venvActivate = converterDir.appendingPathComponent("venv/bin/activate").path

        var cmdArgs = ["converter"]

        // Command based on file type
        let ext = url.pathExtension.lowercased()
        if ext == "html" || ext == "htm" {
            cmdArgs.append("html2pdf")
        } else {
            cmdArgs.append(outputFormat)
        }

        cmdArgs.append("\"\(url.path)\"")

        if fontSize != "normal" {
            cmdArgs.append("-s")
            cmdArgs.append(fontSize)
        }
        if orientation == "landscape" {
            cmdArgs.append("-l")
        }
        if includeToc && outputFormat == "pdf" {
            cmdArgs.append("--toc")
        }
        if useRestructure && outputFormat == "pdf" && ext != "html" && ext != "htm" {
            cmdArgs.append("--restructure")
        }

        let command = cmdArgs.joined(separator: " ")
        let homeDir = FileManager.default.homeDirectoryForCurrentUser.path
        let fullCommand = "source \"\(homeDir)/.zshrc\" 2>/dev/null; source \"\(venvActivate)\" && cd \"\(converterDir.path)\" && \(command)"

        let process = Process()
        process.executableURL = bashPath
        process.arguments = ["-c", fullCommand]

        let pipe = Pipe()
        process.standardOutput = pipe
        process.standardError = pipe

        do {
            try process.run()
            process.waitUntilExit()
            return process.terminationStatus == 0
        } catch {
            return false
        }
    }
}
