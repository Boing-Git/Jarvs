import SwiftUI

struct ContentView: View {
    @State private var statusMessage = "Ready to send signal"

    var body: some View {
        VStack(spacing: 20) {
            Text("Signal Transmitter")
                .font(.largeTitle)
                .bold()
            
            Text(statusMessage)
                .foregroundColor(.secondary)

            Button(action: {
                sendSignal(signalName: "Action_A")
            }) {
                Text("Send Signal A")
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(Color.blue)
                    .foregroundColor(.white)
                    .cornerRadius(10)
            }

            Button(action: {
                sendSignal(signalName: "Action_B")
            }) {
                Text("Send Signal B")
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(Color.green)
                    .foregroundColor(.white)
                    .cornerRadius(10)
            }
        }
        .padding()
    }

    func sendSignal(signalName: String) {
        // Replace with your host machine's local IP address and port
        guard let url = URL(string: "http://192.168.1.50:8080/") else { return }
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        
        let body: [String: Any] = ["signal": signalName, "timestamp": Date().timeIntervalSince1970]
        request.httpBody = try? JSONSerialization.data(withJSONObject: body)
        
        URLSession.shared.dataTask(with: request) { _, response, error in
            DispatchQueue.main.async {
                if let error = error {
                    statusMessage = "Failed: \(error.localizedDescription)"
                } else {
                    statusMessage = "Successfully sent: \(signalName)"
                }
            }
        }.resume()
    }
}

#Preview {
    ContentView()
}