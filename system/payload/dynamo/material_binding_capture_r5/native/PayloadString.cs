using System;
using System.Reflection;
using System.Runtime.Versioning;
using Autodesk.Revit.DB.ExtensibleStorage;

[assembly: AssemblyVersion("1.0.0.5")]
[assembly: AssemblyFileVersion("1.0.0.5")]
[assembly: AssemblyInformationalVersion("MAS-Revit2026-NativePayloadStorage-R5")]
[assembly: TargetFramework(".NETCoreApp,Version=v10.0", FrameworkDisplayName = ".NET 10.0")]

namespace MAS.Revit2026.NativePayloadStorage.R5
{
    // Exactly two public, nongeneric, nonoverloaded entry points. The C#
    // compiler, rather than Python.NET, binds both Revit generic calls.
    public static class PayloadString
    {
        public static void SetPayload(Entity entity, string payload)
        {
            if (entity is null) throw new ArgumentNullException(nameof(entity));
            if (payload is null) throw new ArgumentNullException(nameof(payload));
            entity.Set<string>("Payload", payload);
        }

        public static string GetPayload(Entity entity)
        {
            if (entity is null) throw new ArgumentNullException(nameof(entity));
            return entity.Get<string>("Payload");
        }
    }
}
